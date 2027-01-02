"""Single source of truth for environment-driven configuration.

Every path, URL and feature flag the pipeline needs lives here. Transformation
code must never name a filesystem location directly -- it asks for a table by
logical name (``settings.table_ref("silver_devices")``) and this module decides
whether that resolves to a local Delta path or a Unity Catalog identifier.

That indirection is the entire migration story: moving to Databricks means
setting two environment variables, not editing pipeline code.
"""

from __future__ import annotations

import re
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# A Unity Catalog namespace is `catalog.schema` -- two dot-separated identifiers.
_CATALOG_NAMESPACE = re.compile(r"^[A-Za-z_][\w]*\.[A-Za-z_][\w]*$")


class StorageMode(StrEnum):
    """How a logical table name becomes something Spark can read.

    PATH
        Local / object-store Delta tables addressed by directory:
        ``spark.read.format("delta").load(ref)``.
    CATALOG
        Unity Catalog managed tables addressed by identifier:
        ``spark.read.table(ref)``. This is the Databricks target.
    """

    PATH = "path"
    CATALOG = "catalog"


class Settings(BaseSettings):
    """Environment-driven settings, prefixed ``REGISTRY_``."""

    model_config = SettingsConfigDict(
        env_prefix="REGISTRY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---- Lakehouse -------------------------------------------------------
    # Local: a directory ("./lakehouse"). Databricks: a namespace ("main.registry").
    lakehouse_root: str = "./lakehouse"
    mortality_seed_filename: str = "mortality_seed.yaml"
    storage_mode: StorageMode = StorageMode.PATH

    # ---- Spark -----------------------------------------------------------
    # Ignored on Databricks, where the session is provided by the runtime.
    spark_app_name: str = "medtech-ai-intelligence"
    spark_master: str = "local[*]"
    spark_driver_memory: str = "4g"
    spark_shuffle_partitions: int = 8  # local default; Databricks tunes its own
    spark_ui_enabled: bool = False

    # ---- Sources ---------------------------------------------------------
    # The FDA moves this page: this address was verified live 2026-12-29, when the
    # previous one had become a redirect (finding 0026). A live_network test checks it.
    fda_ai_list_url: str = (
        "https://www.fda.gov/medical-devices/super-intelligence-enabled-medical-devices/"
        "list-super-intelligence-enabled-medical-devices"
    )
    # The page's "Download a CSV File" link. Verified live 2026-09-06 (ADR 0009);
    # the ingester scrapes the page for this link if the known URL stops working,
    # so a media-id change degrades to discovery rather than breaking.
    fda_ai_list_csv_url: str = "https://www.fda.gov/media/178541/download?attachment"
    openfda_base_url: str = "https://api.fda.gov"
    # Host of the bulk files that `<openfda_base_url>/download.json` lists (ADR 0028).
    # A file listed on any other host is refused.
    openfda_download_base_url: str = "https://download.open.fda.gov"
    openfda_api_key: str | None = None
    # Where the openFDA client persists responses keyed by submission number, so
    # an unchanged record is not refetched across runs (ADR 0010). None keeps the
    # cache in memory only (per client instance). Not a Delta table: the client is
    # decoupled from Spark; the bronze/silver join is a separate concern (Issue 2).
    openfda_cache_dir: str | None = None
    # 510(k) Summary PDFs (Issue 4, ADR 0018). The year directory and file name are
    # appended per submission (`pdf{int(yy)}/<K>.pdf`, falling back to `pdf/<K>.pdf`).
    summary_documents_base_url: str = "https://www.accessdata.fda.gov/cdrh_docs"
    # Seconds between *every* request to accessdata.fda.gov, fallbacks and retries
    # included -- the ~1 request/second citizenship rule finding 0011 measured under.
    summary_request_interval_seconds: float = Field(default=1.0, ge=0.0)
    # Documents appended to bronze per write, so a halt or crash loses at most one batch.
    summary_write_batch_size: int = Field(default=50, ge=1)
    # Optional archive of the raw PDF bytes, one `<sha256>.pdf` per document, so a
    # different text extractor can be re-run without refetching (ADR 0018). Never
    # in git and never in Delta; None (the default) keeps no bytes at all.
    summary_pdf_archive_dir: str | None = None

    # ---- LLM-assisted extraction (Issue 4 PR 4D, ADR 0022) ----------------
    # A local Ollama server; only the maintainer's Mac runs one (finding 0023).
    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen3:14b"
    llm_seed: int = 42
    llm_num_ctx: int = Field(default=16384, ge=1024)
    # The output cap: the spike's runaway documents wrote 4,000-9,258 tokens.
    llm_num_predict: int = Field(default=3000, ge=256)
    # Ollama's top-level `think`: qwen3 must be told "false"; gpt-oss takes a level
    # ("low" / "medium" / "high"); "omit" sends no field at all.
    llm_think: Literal["false", "true", "low", "medium", "high", "omit"] = "false"
    # Per request: 3,000 tokens at a throttled 5 tok/s plus prompt evaluation.
    llm_timeout_seconds: float = Field(default=900.0, gt=0)
    # Inputs past this keep their study-bearing pages (the spike's 40k rule).
    llm_max_input_chars: int = Field(default=40_000, ge=1000)
    # Thermal pacing on the fanless Air: rest after every batch, stop when slow.
    llm_batch_size: int = Field(default=5, ge=1)
    llm_rest_seconds: float = Field(default=300.0, ge=0)
    llm_min_tok_s: float = Field(default=6.0, ge=0)

    # ---- HTTP behaviour --------------------------------------------------
    http_timeout_seconds: float = 30.0
    http_max_retries: int = 4
    http_backoff_seconds: float = 2.0
    http_user_agent: str = "medtech-ai-intelligence/0.1 (research; contact via repo)"

    # ---- Curated data files ---------------------------------------------
    # Repo-root `config/` holds hand-maintained lookups (panel taxonomy, company
    # aliases). Overridable so a container or job can mount them elsewhere.
    config_dir: Path = Path(__file__).resolve().parents[3] / "config"

    # ---- Pipeline behaviour ---------------------------------------------
    refresh_cadence_days: int = Field(default=7, ge=1)
    # Secondary-source reconciliation is deferred until the primary pipeline is
    # solid (development plan section 7). Off by default.
    source_cross_check_enabled: bool = False

    @model_validator(mode="after")
    def _validate_root_matches_mode(self) -> Settings:
        if self.storage_mode is StorageMode.CATALOG and not _CATALOG_NAMESPACE.match(
            self.lakehouse_root
        ):
            raise ValueError(
                f"storage_mode=catalog requires lakehouse_root to be a "
                f"catalog.schema namespace (e.g. 'main.registry'), got {self.lakehouse_root!r}"
            )
        return self

    @property
    def mortality_seed_path(self) -> Path:
        """The hand-curated mortality judgements (ADR 0007 stage 2)."""
        return self.config_dir / self.mortality_seed_filename

    @property
    def specialty_taxonomy_path(self) -> Path:
        return self.config_dir / "specialty_taxonomy.yaml"

    @property
    def company_aliases_path(self) -> Path:
        return self.config_dir / "company_aliases.yaml"

    @property
    def safety_link_decisions_path(self) -> Path:
        """A person's decisions on recall and event links (ADR 0030)."""
        return self.config_dir / "safety_link_decisions.yaml"

    @property
    def outcome_evidence_path(self) -> Path:
        """The hand-curated outcome studies (ADR 0031)."""
        return self.config_dir / "outcome_evidence.yaml"

    @property
    def critical_illness_definitions_path(self) -> Path:
        """What each critical illness definition turns on (ADR 0033)."""
        return self.config_dir / "critical_illness_definitions.yaml"

    @property
    def critical_illness_seed_path(self) -> Path:
        """The hand-curated critical illness judgements (ADR 0033)."""
        return self.config_dir / "critical_illness_seed.yaml"

    @property
    def is_catalog_mode(self) -> bool:
        return self.storage_mode is StorageMode.CATALOG

    def table_ref(self, name: str) -> str:
        """Resolve a logical table name to a Spark-addressable reference.

        Returns a directory path in PATH mode and a fully-qualified Unity
        Catalog identifier in CATALOG mode. Callers should pair this with
        :func:`registry.tables.read_table` / ``write_table`` rather than
        branching on the mode themselves.
        """
        if not name or not name.strip():
            raise ValueError("table name must be a non-empty string")
        name = name.strip()
        if self.is_catalog_mode:
            return f"{self.lakehouse_root}.{name}"
        return f"{self.lakehouse_root.rstrip('/')}/{name}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide settings singleton.

    Cached so config is read once. Tests that manipulate the environment should
    construct ``Settings()`` directly, or call ``get_settings.cache_clear()``.
    """
    return Settings()
