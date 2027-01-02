"""Command-line entry point.

Thin by design: each command wires config to a pipeline function and reports
what happened. All logic lives in the modules, so it stays unit-testable
without shelling out.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Annotated

import typer

from registry.config.settings import get_settings

app = typer.Typer(
    help="FDA AI/ML-enabled medical device registry pipeline.",
    no_args_is_help=True,
    add_completion=False,
)


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
    )


@app.command()
def config() -> None:
    """Print the resolved configuration (useful for verifying env wiring)."""
    settings = get_settings()
    typer.echo(settings.model_dump_json(indent=2, exclude={"openfda_api_key"}))
    typer.echo(f"\nbronze_fda_ai_list -> {settings.table_ref('bronze_fda_ai_list')}")


@app.command("ingest-fda-list")
def ingest_fda_list(
    verbose: bool = typer.Option(False, "--verbose", "-v"),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Fetch and parse, but do not write to bronze."
    ),
) -> None:
    """Pull the FDA AI-enabled device list into the bronze Delta table."""
    _setup_logging(verbose)
    from registry.ingest import fda_ai_list

    settings = get_settings()
    snapshot = fda_ai_list.fetch_raw(settings)
    records = snapshot.parse()
    typer.echo(
        f"Fetched {len(records)} rows from {snapshot.url} "
        f"({snapshot.content_kind}, snapshot {snapshot.snapshot_id})"
    )

    if dry_run:
        typer.echo("--dry-run: nothing written.")
        return

    from registry.spark_session import get_spark

    written = fda_ai_list.ingest_snapshot(get_spark(settings), snapshot, settings)
    typer.echo(f"Appended {written} rows to {settings.table_ref('bronze_fda_ai_list')}")


@app.command("build-silver")
def build_silver(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Rebuild `silver_devices` from the newest bronze pull.

    Writes nothing when silver is already built from the same bronze snapshot with
    identical rows (ADR 0015), so a re-run never mints a version to diff.
    """
    _setup_logging(verbose)
    from registry.spark_session import get_spark
    from registry.transform import bronze_to_silver

    settings = get_settings()
    written = bronze_to_silver.run(get_spark(settings), settings)
    if written:
        typer.echo(f"Wrote {written} rows to {settings.table_ref('silver_devices')}")
    else:
        typer.echo(
            f"{settings.table_ref('silver_devices')} is already current "
            "(same bronze snapshot, identical rows); nothing written"
        )


@app.command("enrich-openfda")
def enrich_openfda(
    verbose: bool = typer.Option(False, "--verbose", "-v"),
    limit: int = typer.Option(
        0, "--limit", help="Enrich only the first N devices (for a cheap trial run)."
    ),
) -> None:
    """Fetch openFDA facts for every silver device into `silver_device_enrichment`.

    Separate from `build-silver` on purpose (ADR 0013): rebuilding silver stays
    offline and free, and re-fetching is a deliberate act.
    """
    _setup_logging(verbose)
    from registry.spark_session import get_spark
    from registry.transform import enrichment

    settings = get_settings()
    written = enrichment.run(get_spark(settings), settings, limit=limit or None)
    typer.echo(f"Enriched {written} devices into {settings.table_ref('silver_device_enrichment')}")


@app.command("fetch-summaries")
def fetch_summaries(
    verbose: bool = typer.Option(False, "--verbose", "-v"),
    limit: int = typer.Option(0, "--limit", help="Fetch at most N documents (a cheap trial)."),
    only: Annotated[
        list[str] | None,
        typer.Option(
            "--only",
            help="Fetch exactly these K-numbers (repeat, or comma-separate), even if fetched.",
        ),
    ] = None,
) -> None:
    """Fetch 510(k) Summary PDFs into `bronze_summary_documents` as per-page text.

    Needs accessdata.fda.gov, so it runs on a network-permitted host only (ADR 0018).
    Resumable: documents already in bronze are skipped, so re-run after a halt.
    """
    _setup_logging(verbose)
    from registry.ingest import summary_documents
    from registry.spark_session import get_spark

    numbers = [n.strip().upper() for value in only or [] for n in value.split(",") if n.strip()]
    settings = get_settings()
    try:
        result = summary_documents.run(
            get_spark(settings), settings, limit=limit or None, only=numbers or None
        )
    except summary_documents.SummaryFetchError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(
        f"Fetched {result.attempted} document(s): {result.found} found, "
        f"{result.not_found} not found, {result.unchanged} unchanged since the last fetch"
    )
    typer.echo(
        f"Appended {result.written} row(s) to {settings.table_ref(summary_documents.BRONZE_TABLE)}"
    )
    for text_class, count in sorted(result.text_classes.items()):
        typer.echo(f"  {text_class:<12} {count}")
    if result.already_fetched:
        typer.echo(f"Skipped {result.already_fetched} already in bronze.")
    if result.deferred:
        typer.echo(
            f"  deferred: {len(result.deferred)} De Novo/PMA Summary filing(s) -- "
            "document URLs not verified (ADR 0018)"
        )
    if result.halted:
        typer.echo(
            f"Stopped early: {result.halted}. Everything fetched so far is in bronze; "
            "wait, then re-run to resume.",
            err=True,
        )
        raise typer.Exit(code=1)


@app.command("extract-documents")
def extract_documents(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Read predicates, cybersecurity and PCCP out of the stored Summary text.

    Offline and deterministic (ADR 0019): reads `bronze_summary_documents`, rebuilds
    `silver_document_extraction`, and prints the yields to compare with finding 0019.
    Run `build-silver` afterwards to carry the results onto `silver_devices`.
    """
    _setup_logging(verbose)
    from registry.spark_session import get_spark
    from registry.transform import document_extraction

    settings = get_settings()
    try:
        result = document_extraction.run(get_spark(settings), settings)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    table = settings.table_ref(document_extraction.EXTRACTION_TABLE)
    typer.echo(
        f"Wrote {result.written} row(s) to {table} "
        f"(extractor {document_extraction.EXTRACTOR_VERSION})"
    )
    for line in result.yields.lines():
        typer.echo(f"  {line}")


@app.command("extract-intended-use")
def extract_intended_use(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Read each device's own intended-use statement, verbatim, out of its Summary.

    Offline (ADR 0021): reuses the page roles `extract-documents` stored rather than
    re-segmenting, rebuilds `silver_intended_use`, and prints coverage against
    finding 0019's 99.7%. `monitor` and `curation-candidates` read the result.
    """
    _setup_logging(verbose)
    from registry.spark_session import get_spark
    from registry.transform import intended_use

    settings = get_settings()
    try:
        result = intended_use.run(get_spark(settings), settings)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    table = settings.table_ref(intended_use.INTENDED_USE_TABLE)
    typer.echo(
        f"Wrote {result.written} row(s) to {table} (extractor {intended_use.INTENDED_USE_VERSION})"
    )
    for line in result.yields.lines():
        typer.echo(f"  {line}")


@app.command("curation-candidates")
def curation_candidates(
    csv_path: Annotated[
        Path | None, typer.Option("--csv", help="Also write the batch to this CSV file.")
    ] = None,
    limit: Annotated[int, typer.Option(help="Candidates to print (the CSV has all).")] = 50,
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """The next curation batch: devices whose own intended use trips the stage-1
    keyword pass but which config/mortality_seed.yaml has not reviewed -- in a
    cardiometabolic specialty, or another one whose statement speaks of the heart.

    Also measures stage 1 on the curated devices: the curator's excerpt vs the
    device's full statement (`keyword_disagrees`). Evidence only; writes no flag.
    """
    _setup_logging(verbose)
    from registry.mart import curation_candidates as cc
    from registry.spark_session import get_spark

    settings = get_settings()
    try:
        report = cc.build(get_spark(settings), settings)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc

    typer.echo("Stage 1 on the curated devices (ADR 0007; finding 0014 is the baseline):")
    for line in report.agreement.lines():
        typer.echo(f"  {line}")
    by_language = sum(c.scope == "statement" for c in report.candidates)
    typer.echo(
        f"\n{len(report.candidates)} candidate(s): {len(report.candidates) - by_language} among "
        f"{report.devices_in_scope} cardiometabolic device(s) "
        f"({report.in_scope_with_statement} with a statement read), {by_language} from "
        "another specialty by cardiovascular language:"
    )
    for c in report.candidates[:limit]:
        when = f"{c.decision_date:%Y-%m-%d}" if c.decision_date else "----------"
        pages = ",".join(map(str, c.intended_use_pages))
        typer.echo(
            f"  {c.submission_number:<10} {when}  {c.specialty_category:<14} {c.scope:<9} "
            f"[{', '.join(c.keyword_hits)}]  {c.device_name[:50]}"
        )
        typer.echo(f"      {c.intended_use_basis} p{pages}  {c.source_url or ''}")
        typer.echo(f"      {c.intended_use_text[:200]}")
    if len(report.candidates) > limit:
        typer.echo(f"  ... {len(report.candidates) - limit} more (use --csv for all)")
    if csv_path is not None:
        cc.write_csv(report.candidates, csv_path)
        typer.echo(f"Wrote {len(report.candidates)} candidate(s) to {csv_path}")


@app.command("ci-candidates")
def ci_candidates(
    condition: Annotated[
        str | None, typer.Option(help="Only this condition, e.g. cancer or heart_attack.")
    ] = None,
    csv_path: Annotated[
        Path | None, typer.Option("--csv", help="Also write the candidates to this CSV file.")
    ] = None,
    limit: Annotated[int, typer.Option(help="To print for each condition (the CSV has all).")] = 20,
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Devices to read for the critical illness list, by condition, with the sentence that
    matched. Candidates only: nothing is judged, and no table is written."""
    _setup_logging(verbose)
    from registry.mart import critical_illness_candidates as cc
    from registry.schemas import CI_CONDITIONS
    from registry.spark_session import get_spark
    from registry.transform import critical_illness

    settings = get_settings()
    if condition is not None and condition not in CI_CONDITIONS:
        typer.echo(f"No condition {condition}. Use one of: {', '.join(CI_CONDITIONS)}", err=True)
        raise typer.Exit(code=1)
    try:
        definitions = critical_illness.load_definitions(settings)
        report = cc.build(get_spark(settings), settings)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc

    shown = [c for c in report.candidates if condition in (None, c.condition)]
    for name in [condition] if condition else CI_CONDITIONS:
        found = [c for c in shown if c.condition == name]
        coded = sum(c.matched_by == "product_code" for c in found)
        typer.echo(f"\n{name}: {len(found)} candidate(s), {coded} by product code")
        for source, definition in definitions[name].items():
            typer.echo(f"  {source.upper()} p{definition.pages}: {definition.turns_on}")
        for c in found[:limit]:
            when = f"{c.decision_date:%Y-%m-%d}" if c.decision_date else "----------"
            typer.echo(
                f"  {c.submission_number:<10} {when}  {c.product_code or '---'}  "
                f"[{', '.join(c.terms[:4]) or 'product code only'}]  {c.device_name[:50]}"
            )
            typer.echo(f"      {(c.sentence or 'No sentence to show. Read the document.')[:200]}")
        if len(found) > limit:
            typer.echo(f"  ... {len(found) - limit} more (use --limit, or --csv for all)")
        aside = sum(pair[0] == name for pair in report.set_aside)
        ruled_out = sum(pair[0] == name for pair in report.ruled_out)
        typer.echo(
            f"  Not listed: {aside} set aside by product code (treatment or general imaging), "
            f"{ruled_out} that use a term only to rule it out"
        )
    typer.echo(
        f"\n{report.judged} device and condition pair(s) already in the seed are left out.\n"
        f"{len(report.no_statement)} more device(s) have no statement to search, and no product code to go by:"
    )
    for d in report.no_statement[:limit]:
        typer.echo(
            f"  {d['submission_number']:<10} {d['product_code'] or '---'}  {d['device_name'][:60]}"
        )
    if len(report.no_statement) > limit:
        typer.echo(f"  ... {len(report.no_statement) - limit} more (use --limit)")
    typer.echo("Not judged, and not listed, do not mean not relevant.")
    if csv_path is not None:
        cc.write_csv(shown, csv_path)
        typer.echo(f"Wrote {len(shown)} candidate(s) to {csv_path}")


@app.command("extract-evidence")
def extract_evidence(
    only: Annotated[
        list[str] | None, typer.Option("--only", help="Submission(s) to send, in this order.")
    ] = None,
    limit: Annotated[int | None, typer.Option(help="At most this many documents.")] = None,
    specialty: Annotated[
        list[str] | None,
        typer.Option("--specialty", help="Only these specialty categories (e.g. cardiovascular)."),
    ] = None,
    model: Annotated[
        str | None, typer.Option(help="Ollama model; default REGISTRY_LLM_MODEL.")
    ] = None,
    exclude_gold: Annotated[
        list[Path] | None,
        typer.Option("--exclude-gold", help="Skip every document in this gold CSV (repeatable)."),
    ] = None,
    exclude: Annotated[
        list[str] | None, typer.Option("--exclude", help="Skip this document (repeatable).")
    ] = None,
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Ask a local model (Ollama) for study evidence, then check every value.

    Mac only: needs a running Ollama server (ADR 0022). Scoped by design -- --only or
    --limit is required -- and paced for a fanless laptop (rests between batches,
    stops below REGISTRY_LLM_MIN_TOK_S). Resumable. Run it under `caffeinate -i`.
    Appends the raw answers to bronze_llm_responses, then rebuilds silver_llm_evidence.
    """
    _setup_logging(verbose)
    from registry.llm_extraction import draw as dr
    from registry.llm_extraction import run as llm_run
    from registry.llm_extraction.provider import OllamaProvider, ProviderError
    from registry.spark_session import get_spark

    if not only and limit is None:
        typer.echo(llm_run.UNSCOPED_RUN, err=True)
        raise typer.Exit(code=1)
    settings = get_settings()
    spark = get_spark(settings)
    try:
        outcome = llm_run.extract_run(
            spark,
            settings,
            OllamaProvider(settings, model=model),
            only=only or (),
            limit=limit,
            specialties=specialty or (),
            exclude=dr.submissions_in(exclude_gold or []) | {k.upper() for k in exclude or []},
        )
    except (ValueError, ProviderError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    statuses = ", ".join(f"{s} {n}" for s, n in sorted(outcome.statuses.items())) or "none"
    typer.echo(f"Run {outcome.run_id}: {len(outcome.records)} document(s) ({statuses})")
    if outcome.stopped:
        typer.echo(f"Stopped early: {outcome.stopped}")
    if outcome.records:
        _report_evidence(llm_run.build_evidence(spark, settings), settings)


def _report_evidence(build, settings) -> None:
    from registry.llm_extraction import run as llm_run

    typer.echo(f"Wrote {build.written} row(s) to {settings.table_ref(llm_run.EVIDENCE_TABLE)}")
    for yields in build.yields:
        for line in yields.lines():
            typer.echo(f"  {line}")


@app.command("build-evidence")
def build_evidence(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Re-check every recorded model answer into silver_llm_evidence. Offline.

    Run after a change to the checks: bronze_llm_responses keeps every answer, so a
    rule change never needs the model again (ADR 0022).
    """
    _setup_logging(verbose)
    from registry.llm_extraction import run as llm_run
    from registry.spark_session import get_spark

    settings = get_settings()
    try:
        build = llm_run.build_evidence(get_spark(settings), settings)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    _report_evidence(build, settings)


_DEFAULT_GOLD = Path("tests/fixtures/llm_extraction/gold_set_v1.csv")


@app.command("score-gold")
def score_gold(
    gold_path: Annotated[
        Path, typer.Option("--gold", help="The labelled gold CSV.")
    ] = _DEFAULT_GOLD,
    recorded: Annotated[
        Path | None,
        typer.Option(help="Score recorded responses in this directory instead of the lakehouse."),
    ] = None,
    prompt_version: Annotated[
        str | None, typer.Option(help="Which prompt's run to score (lakehouse).")
    ] = None,
    model_digest: Annotated[
        str | None, typer.Option(help="Which model's run to score, by digest prefix (lakehouse).")
    ] = None,
    bar: Annotated[
        float | None, typer.Option(help="Report each field against this precision.")
    ] = None,
    min_judged: Annotated[
        int, typer.Option(help="Judged rows a field needs to clear the bar.")
    ] = 10,
    rows: Annotated[bool, typer.Option("--rows", help="Also print every scored gold row.")] = False,
) -> None:
    """Score one run against a gold set: per field, per check status, per stratum.

    The precision that matters is of what the checks accept. A field ships only when
    it clears the agreed bar on a fresh gold draw (handoff §3 rule 6); this reports,
    it never decides.
    """
    from registry.llm_extraction import gold
    from registry.llm_extraction import run as llm_run

    if recorded is not None:
        evidence = llm_run.evidence_from_recorded(recorded)
    else:
        from registry.spark_session import get_spark

        settings = get_settings()
        evidence = llm_run.read_evidence(get_spark(settings), settings)
    evidence = _one_run(evidence, prompt_version, model_digest)
    try:
        result = gold.score(gold.load_gold(gold_path), evidence)
    except ValueError as exc:
        typer.echo(f"{exc}\n(pick one with --prompt-version / --model-digest)", err=True)
        raise typer.Exit(code=1) from exc
    combo = {(e.model, e.model_digest[:12], e.prompt_version) for e in evidence}
    typer.echo(f"Gold {gold_path.name}: {len(result.scored)} row(s) against {sorted(combo)}")
    for line in result.lines(bar=bar, min_judged=min_judged):
        typer.echo(line)
    if rows:
        typer.echo("ROWS")
        for line in result.row_lines():
            typer.echo(line)


def _one_run(evidence, prompt_version, model_digest):
    return [
        e
        for e in evidence
        if (prompt_version is None or e.prompt_version == prompt_version)
        and (model_digest is None or e.model_digest.startswith(model_digest))
    ]


@app.command("draw-gold")
def draw_gold(
    out: Annotated[
        Path, typer.Option(help="The key CSV; .blind.csv and .strata.csv go beside it.")
    ],
    prompt_version: Annotated[str, typer.Option(help="The run to draw from.")],
    model_digest: Annotated[
        str | None, typer.Option(help="Digest prefix, when several models ran the prompt.")
    ] = None,
    seed: Annotated[int, typer.Option(help="Sampling seed (record it in the finding).")] = 20261021,
    exclude_gold: Annotated[
        list[Path] | None,
        typer.Option("--exclude-gold", help="Skip every document in this gold CSV (repeatable)."),
    ] = None,
    exclude: Annotated[
        list[str] | None, typer.Option("--exclude", help="Skip this document (repeatable).")
    ] = None,
    recorded: Annotated[
        Path | None, typer.Option(help="Draw from recorded responses instead of the lakehouse.")
    ] = None,
    documents: Annotated[
        Path | None,
        typer.Option(help="Also write each drawn document's full text here, for the labeller."),
    ] = None,
) -> None:
    """Draw a fresh gold set from one run: a key, a blind labelling sheet, strata counts.

    Samples by stratum (accepted and rejected values), reproducibly, from documents not
    in the excluded gold sets -- the bar is judged on documents nobody tuned on (ADR 0022).
    Label the .blind.csv, then `registry merge-gold`.
    """
    from registry.llm_extraction import draw as dr
    from registry.llm_extraction import run as llm_run

    if recorded is not None:
        evidence = llm_run.evidence_from_recorded(recorded)
    else:
        from registry.spark_session import get_spark

        settings = get_settings()
        evidence = llm_run.read_evidence(get_spark(settings), settings)
    evidence = _one_run(evidence, prompt_version, model_digest)
    if not evidence:
        typer.echo(f"No evidence for prompt {prompt_version!r}", err=True)
        raise typer.Exit(code=1)
    excluded = dr.submissions_in(exclude_gold or []) | {k.upper() for k in exclude or []}
    try:
        result = dr.draw(evidence, seed=seed, exclude=excluded)
    except ValueError as exc:
        typer.echo(f"{exc}\n(pick one with --model-digest)", err=True)
        raise typer.Exit(code=1) from exc
    key, blind, strata = dr.write(result, out)
    typer.echo(
        f"Drew {len(result.rows)} row(s) from {result.documents} document(s) "
        f"({len(excluded)} excluded), seed {seed}"
    )
    for name, population in result.population.items():
        typer.echo(f"  {name:<24} drew {result.drawn[name]:>3} of {population:>4}")
    typer.echo(f"Key: {key}\nLabel this (blind): {blind}\nStrata: {strata}")
    if documents is not None:
        if recorded is not None:
            typer.echo("--documents needs the lakehouse (the page text is in bronze)", err=True)
            raise typer.Exit(code=1)
        drawn = sorted({r["submission_number"] for r in result.rows})
        docs = llm_run.document_inputs(get_spark(settings), settings, only=drawn)
        written = dr.write_documents(docs, documents)
        typer.echo(f"Full text of {len(written)} document(s): {documents}")


@app.command("merge-gold")
def merge_gold(
    key: Annotated[Path, typer.Option(help="The key CSV draw-gold wrote.")],
    labelled: Annotated[Path, typer.Option(help="The labelled .blind.csv.")],
    out: Annotated[Path, typer.Option(help="The gold set to write (score-gold --gold reads it).")],
) -> None:
    """Put a labelled blind sheet back onto its key, row by row."""
    from registry.llm_extraction import draw as dr

    try:
        labelled_rows = dr.merge(key, labelled, out)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"Wrote {out}: {labelled_rows} labelled row(s)")


@app.command("build-performance")
def build_performance(
    prompt_version: Annotated[
        str | None, typer.Option(help="The run to ship from; default the current prompt.")
    ] = None,
    model_digest: Annotated[
        str | None, typer.Option(help="Digest prefix, when several models ran the prompt.")
    ] = None,
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Choose each device's headline sensitivity / specificity from one LLM run.

    Offline. Reads silver_llm_evidence, keeps accepted subject-device results, picks
    one figure per measure by ADR 0023's rule and rebuilds silver_device_performance.
    `build-mart` then joins the figures onto the curated rows of silver_evidence.
    """
    _setup_logging(verbose)
    from registry.llm_extraction import performance
    from registry.llm_extraction import schema as sc
    from registry.spark_session import get_spark

    settings = get_settings()
    try:
        build = performance.run(
            get_spark(settings),
            settings,
            prompt_version=prompt_version or sc.PROMPT_VERSION,
            model_digest=model_digest,
        )
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    table = settings.table_ref(performance.PERFORMANCE_TABLE)
    typer.echo(f"Wrote {build.written} row(s) to {table} (rule {performance.SELECTION_VERSION})")
    for line in build.yields.lines():
        typer.echo(f"  {line}")


@app.command("enrich-predicates")
def enrich_predicates(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Fetch each primary predicate's decision date from openFDA (for predicate_age_days).

    Needs api.fda.gov, so it runs where `enrich-openfda` runs; cached like it (ADR 0010).
    """
    _setup_logging(verbose)
    from registry.spark_session import get_spark
    from registry.transform import predicate_dates

    settings = get_settings()
    try:
        written = predicate_dates.run(get_spark(settings), settings)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(
        f"Fetched {written} predicate decision date(s) into "
        f"{settings.table_ref(predicate_dates.DATES_TABLE)}"
    )


@app.command("build-mart")
def build_mart(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Load the curated mortality seed and outcome studies, and rebuild the gold mart.

    Only devices with a *confirmed* judgement qualify (ADR 0007): a keyword hit is
    a lead to review, never an answer. Likewise only confirmed outcome studies are
    counted (ADR 0031).
    """
    _setup_logging(verbose)
    from registry.mart import mortality_relevant
    from registry.spark_session import get_spark
    from registry.transform import mortality_seed, outcome_evidence

    settings = get_settings()
    # Read first: a bad file stops the build before anything is written.
    try:
        studies = outcome_evidence.load(settings)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    spark = get_spark(settings)

    curated = mortality_seed.run(spark, settings)
    typer.echo(f"Loaded {curated} curated judgement(s) into {mortality_seed.EVIDENCE_TABLE}")
    outcome_evidence.write(spark, studies, settings)
    typer.echo(outcome_evidence.review_line(studies))

    written = mortality_relevant.run(spark, settings)
    typer.echo(f"Wrote {written} row(s) to {settings.table_ref(mortality_relevant.MART_TABLE)}")
    if curated and not written:
        typer.echo("Note: judgements exist but none are confirmed True.")
    devices = mortality_relevant.written_devices(spark, settings)
    for submission, study in outcome_evidence.unmatched(studies, devices):
        typer.echo(
            f"  WARNING  the outcome study {submission} / {study} matches no device in the "
            "mart: check the submission number"
        )


@app.command("fetch-safety")
def fetch_safety(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Pull recalls (all devices) and adverse events (confirmed devices) from openFDA.

    Appends to `bronze_openfda_safety` (ADR 0028). Downloads about 390 MB and never
    uses the openFDA cache, because recalls and reports change. Run `build-safety` next.
    """
    _setup_logging(verbose)
    from registry.ingest import openfda_safety
    from registry.ingest.openfda_client import OpenFdaError
    from registry.spark_session import get_spark

    settings = get_settings()
    try:
        pulls = openfda_safety.run(get_spark(settings), settings)
    except (ValueError, OpenFdaError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    recall = next(p for p in pulls if p.source == "recall")
    events = [p for p in pulls if p.source == "event"]
    typer.echo(
        f"Fetched {len(recall.records)} of {recall.total_available} recall(s) that list one of "
        f"{len(recall.submissions_checked)} device(s)"
    )
    typer.echo(
        f"Fetched {sum(len(p.records) for p in events)} event report(s) for "
        f"{len(events)} confirmed device(s)"
    )
    typer.echo(
        f"Appended {len(pulls)} pull(s) to {settings.table_ref(openfda_safety.BRONZE_TABLE)}"
    )


@app.command("build-safety")
def build_safety(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Link the newest recall and event pulls to devices, and count them. Offline.

    A shared number is accepted only when the maker or brand agrees too (ADR 0029), or a
    person says so in config/safety_link_decisions.yaml (ADR 0030). Everything else waits
    as `needs_review`: list it with `review-safety`.
    """
    _setup_logging(verbose)
    from registry.lakehouse_report import safety_lines
    from registry.spark_session import get_spark
    from registry.transform import safety_links

    settings = get_settings()
    try:
        built = safety_links.run(get_spark(settings), settings)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    for name, rows in (
        (safety_links.RECALLS_TABLE, built.recalls),
        (safety_links.EVENTS_TABLE, built.events),
        (safety_links.SUMMARY_TABLE, built.summaries),
    ):
        typer.echo(f"Wrote {len(rows)} row(s) to {settings.table_ref(name)}")
    for line in safety_lines([s.model_dump() for s in built.summaries], built.recalls):
        typer.echo(line)
    for submission, record in built.unmatched_decisions:
        typer.echo(
            f"  WARNING  the decision on {submission} / {record} matches no link: check the "
            "numbers, or openFDA no longer lists it"
        )


@app.command("review-safety")
def review_safety(
    device: Annotated[
        str | None, typer.Option(help="List every waiting link of this one device.")
    ] = None,
    limit: Annotated[int, typer.Option(min=1, help="Links to print for each device.")] = 5,
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """List the recall and event links waiting for a person (ADR 0030). Writes nothing.

    Record an answer in config/safety_link_decisions.yaml, then run `build-safety`.
    """
    _setup_logging(verbose)
    from registry import tables
    from registry.lakehouse_report import review_lines
    from registry.spark_session import get_spark
    from registry.transform import safety_links

    settings = get_settings()
    spark = get_spark(settings)
    names = (safety_links.RECALLS_TABLE, safety_links.EVENTS_TABLE)
    if not all(tables.table_exists(spark, settings, name) for name in names):
        typer.echo("No safety tables yet. Run: uv run registry build-safety", err=True)
        raise typer.Exit(code=1)
    recalls, events = (tables.read_table(spark, settings, name).collect() for name in names)
    for line in review_lines(recalls, events, limit=limit, device=device and device.upper()):
        typer.echo(line)


@app.command()
def monitor(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Diff the two most recent silver snapshots and append leads to `gold_device_leads`.

    Leads are built from pre-curation signals (ADR 0016) and recorded once per
    snapshot pair (ADR 0017), so re-running is safe.
    """
    _setup_logging(verbose)
    from registry.mart import leads
    from registry.spark_session import get_spark

    settings = get_settings()
    result = leads.run(get_spark(settings), settings)
    table = settings.table_ref(leads.LEADS_TABLE)

    if result.status == "no_pair":
        typer.echo("Fewer than two distinct snapshots in silver; nothing to diff.")
    elif result.status == "history_barrier":
        typer.echo(
            f"Not diffing: unrecognised Delta operation {result.barrier_operation!r} sits "
            "between the snapshots in silver's history, so the pair cannot be trusted. "
            "To set a new baseline, run `registry build-silver` against the current "
            "bronze now, before the next ingest; the following pull then diffs against "
            "it. If the operation never changes rows, classify it in registry/tables.py.",
            err=True,
        )
        raise typer.Exit(code=1)
    elif result.status == "already_recorded":
        typer.echo(
            f"Leads for {result.prev_snapshot_id} -> {result.curr_snapshot_id} are already "
            f"in {table}; nothing appended."
        )
    else:
        typer.echo(
            f"Recorded {len(result.leads)} lead(s) for {result.prev_snapshot_id} -> "
            f"{result.curr_snapshot_id} in {table}"
        )
        for category, count in result.counts.items():
            typer.echo(f"  {category:<20} {count}")
        if result.removals_suppressed:
            typer.echo(
                f"Warning: {result.removals_suppressed} removal lead(s) not recorded; the "
                "newest pull looks truncated.",
                err=True,
            )
        if result.relistings_suppressed:
            typer.echo(
                f"Warning: {result.relistings_suppressed} relisting lead(s) not recorded; "
                "the previous pull looks truncated.",
                err=True,
            )
    for category, reason in leads.DEFERRED_CATEGORIES.items():
        typer.echo(f"  deferred: {category} -- {reason}")


@app.command()
def inspect() -> None:
    """Report what the local lakehouse holds, and exit non-zero if it looks wrong."""
    from registry import lakehouse_report
    from registry.spark_session import get_spark

    settings = get_settings()
    report = lakehouse_report.build_report(get_spark(settings), settings)
    for line in report.lines:
        typer.echo(line)
    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def smoke() -> None:
    """Verify Spark + Delta work end to end (the Phase 0 acceptance check)."""
    from registry import tables
    from registry.spark_session import get_spark

    settings = get_settings()
    spark = get_spark(settings)
    typer.echo(f"Spark {spark.version} up.")

    df = spark.createDataFrame([(1, "ok")], "id int, status string")
    tables.write_table(df, settings, "_smoke_test", mode="overwrite")
    count = tables.read_table(spark, settings, "_smoke_test").count()
    typer.echo(f"Delta round-trip OK ({count} row).")


if __name__ == "__main__":
    app()
