"""Schema tests: Pydantic models and their Spark StructType mirrors must agree."""

from __future__ import annotations

import datetime as dt

import pytest
from pyspark.sql.types import (
    ArrayType,
    BooleanType,
    DateType,
    DoubleType,
    LongType,
    StringType,
    StructType,
    TimestampType,
)

from registry import schemas
from registry.schemas import (
    CompanyRecord,
    DeviceRecord,
    EvidenceRecord,
    spark_schema_for,
)


class TestTypeMapping:
    def test_maps_primitives(self):
        fields = {f.name: f.dataType for f in spark_schema_for(DeviceRecord).fields}
        assert isinstance(fields["submission_number"], StringType)
        assert isinstance(fields["decision_date"], DateType)
        assert isinstance(fields["has_pccp"], BooleanType)
        assert isinstance(fields["predicate_age_days"], LongType)

    def test_maps_optional_float(self):
        fields = {f.name: f.dataType for f in spark_schema_for(EvidenceRecord).fields}
        assert isinstance(fields["sensitivity"], DoubleType)

    def test_maps_list_of_str_to_array(self):
        fields = {f.name: f.dataType for f in spark_schema_for(CompanyRecord).fields}
        assert isinstance(fields["raw_name_variants"], ArrayType)
        assert isinstance(fields["raw_name_variants"].elementType, StringType)

    def test_literal_maps_to_string(self):
        fields = {f.name: f.dataType for f in spark_schema_for(DeviceRecord).fields}
        assert isinstance(fields["pathway"], StringType)
        assert isinstance(fields["device_class"], StringType)

    def test_nullability_follows_optionality(self):
        fields = {f.name: f for f in spark_schema_for(DeviceRecord).fields}
        assert fields["submission_number"].nullable is False
        assert fields["applicant_resolved"].nullable is True

    def test_datetime_maps_to_timestamp(self):
        fields = {
            f.name: f.dataType for f in spark_schema_for(schemas.BronzeFdaAiListRecord).fields
        }
        assert isinstance(fields["ingested_at"], TimestampType)

    def test_unsupported_type_raises(self):
        from pydantic import BaseModel

        class Bad(BaseModel):
            thing: complex

        with pytest.raises(TypeError, match="Unsupported"):
            spark_schema_for(Bad)


class TestFieldParity:
    """A generated schema is only useful if it cannot drift from the model."""

    @pytest.mark.parametrize(
        "model",
        [
            DeviceRecord,
            EvidenceRecord,
            CompanyRecord,
            schemas.BronzeFdaAiListRecord,
            schemas.BronzeSummaryDocumentRecord,
            schemas.DeviceEnrichmentRecord,
            schemas.LeadRecord,
            schemas.DocumentExtractionRecord,
            schemas.PredicateDateRecord,
            schemas.IntendedUseRecord,
            schemas.BronzeLlmResponseRecord,
            schemas.LlmEvidenceRecord,
            schemas.DevicePerformanceRecord,
            schemas.CriticalIllnessRecord,
            schemas.OutcomeEvidenceRecord,
        ],
    )
    def test_every_model_field_appears_in_the_struct(self, model):
        struct = spark_schema_for(model)
        assert [f.name for f in struct.fields] == list(model.model_fields)

    def test_schema_is_a_struct_type(self):
        assert isinstance(spark_schema_for(DeviceRecord), StructType)


class TestDeviceRecord:
    def _valid(self, **overrides):
        base = {
            "submission_number": "K243456",
            "device_name": "CaRi-Heart",
            "applicant_raw": "Caristo Diagnostics Ltd",
            "decision_date": dt.date(2024, 11, 1),
            "pathway": "510k",
            "specialty_panel": "Radiology",
            "specialty_category": "cardiovascular",
            "product_code": "QIH",
            "device_class": "II",
            "has_pccp": False,
            "cybersecurity_statement_present": True,
            "source_url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?ID=K243456",
            "source_snapshot_id": "b1efeb680371f44c",
        }
        base.update(overrides)
        return DeviceRecord(**base)

    def test_valid_record_round_trips(self):
        rec = self._valid()
        assert rec.submission_number == "K243456"
        assert rec.applicant_resolved is None

    def test_submission_number_is_normalised_to_upper(self):
        assert self._valid(submission_number=" k243456 ").submission_number == "K243456"

    def test_rejects_unknown_pathway(self):
        with pytest.raises(ValueError):
            self._valid(pathway="premarket_notification")

    def test_rejects_unknown_device_class(self):
        with pytest.raises(ValueError):
            self._valid(device_class="IV")

    def test_rejects_blank_submission_number(self):
        with pytest.raises(ValueError):
            self._valid(submission_number="   ")


class TestSnapshotStamp:
    """ADR 0015 Decision 3: every silver row names the bronze snapshot it came from."""

    def _row(self, **overrides):
        base = {
            "submission_number": "K243456",
            "device_name": "CaRi-Heart",
            "decision_date": dt.date(2024, 11, 1),
            "pathway": "510k",
            "specialty_panel": "Radiology",
            "specialty_category": "cardiovascular",
            "product_code": "QIH",
            "source_url": "https://example.org/K243456",
            "source_snapshot_id": "b1efeb680371f44c",
        }
        base.update(overrides)
        return base

    def test_the_stamp_is_kept(self):
        assert DeviceRecord(**self._row()).source_snapshot_id == "b1efeb680371f44c"

    def test_the_stamp_is_required(self):
        """A silver row with no lineage cannot be paired back to bronze."""
        row = self._row()
        del row["source_snapshot_id"]
        with pytest.raises(ValueError, match="source_snapshot_id"):
            DeviceRecord(**row)

    def test_a_blank_stamp_is_rejected(self):
        with pytest.raises(ValueError):
            DeviceRecord(**self._row(source_snapshot_id="  "))

    def test_the_spark_mirror_is_a_non_null_string(self):
        fields = {f.name: f for f in spark_schema_for(DeviceRecord).fields}
        assert isinstance(fields["source_snapshot_id"].dataType, StringType)
        assert fields["source_snapshot_id"].nullable is False


class TestOptionalUntilEnriched:
    """ADR 0012: openFDA-dependent fields are None until enrichment runs."""

    def _list_only(self, **overrides):
        """Exactly what the FDA AI list alone can supply — no openFDA fields."""
        base = {
            "submission_number": "K243456",
            "device_name": "CaRi-Heart",
            "applicant_raw": "Caristo Diagnostics Ltd",
            "decision_date": dt.date(2024, 11, 1),
            "pathway": "510k",
            "specialty_panel": "Radiology",
            "specialty_category": "cardiovascular",
            "product_code": "QIH",
            "source_url": "https://example.org/K243456",
            "source_snapshot_id": "b1efeb680371f44c",
        }
        base.update(overrides)
        return DeviceRecord(**base)

    def test_a_row_can_be_built_from_the_ai_list_alone(self):
        """The point of the change: no openFDA round trip needed to construct a row."""
        rec = self._list_only()
        assert rec.device_class is None
        assert rec.has_pccp is None
        assert rec.cybersecurity_statement_present is None

    def test_none_is_distinct_from_false(self):
        """`None` = not yet enriched; `False` = enriched and the answer was no."""
        unenriched = self._list_only()
        enriched = self._list_only(has_pccp=False, cybersecurity_statement_present=False)
        assert unenriched.has_pccp is None
        assert enriched.has_pccp is False
        assert unenriched.has_pccp != enriched.has_pccp

    def test_none_device_class_is_distinct_from_unclassified(self):
        """`None` = not enriched; "unclassified" = the FDA's own classification."""
        assert self._list_only().device_class is None
        assert self._list_only(device_class="unclassified").device_class == "unclassified"

    def test_enriched_values_still_validate(self):
        rec = self._list_only(
            device_class="II", has_pccp=True, cybersecurity_statement_present=True
        )
        assert rec.device_class == "II"

    def test_an_invalid_device_class_is_still_rejected(self):
        """Optional must not mean unvalidated."""
        with pytest.raises(ValueError):
            self._list_only(device_class="IV")

    def test_the_spark_mirror_marks_them_nullable(self):
        fields = {f.name: f for f in spark_schema_for(DeviceRecord).fields}
        for name in ("device_class", "has_pccp", "cybersecurity_statement_present"):
            assert fields[name].nullable is True, name

    def test_supplement_columns_exist_and_are_nullable(self):
        fields = {f.name: f for f in spark_schema_for(DeviceRecord).fields}
        for name in ("pma_base_number", "pma_supplement_number"):
            assert fields[name].nullable is True, name


class TestEvidenceRecord:
    def _valid(self, **overrides):
        base = {
            "submission_number": "K243456",
            "reports_sensitivity_specificity": True,
            "sensitivity": 0.91,
            "specificity": 0.88,
            "discloses_demographics": False,
            "intended_use_text": "Estimates cardiovascular risk of death.",
            "mortality_keyword_flag": True,
        }
        base.update(overrides)
        return EvidenceRecord(**base)

    def test_valid_record(self):
        rec = self._valid()
        assert rec.mortality_keyword_flag is True

    def _seed_only(self, **overrides):
        """A record built from the curated seed alone -- no 510(k) summary read."""
        base = {
            "submission_number": "K243456",
            "intended_use_text": "Estimates cardiovascular risk of death.",
            "intended_use_source": "https://example.test/K243456",
            "mortality_keyword_flag": True,
        }
        base.update(overrides)
        return EvidenceRecord(**base)

    def test_summary_fields_default_to_unread(self):
        """ADR 0014 Decision 4: these come from the 510(k) summary PDF, which
        nothing fetches yet, so a curated record must be constructible without
        asserting anything about a document nobody has read."""
        rec = self._seed_only()
        assert rec.reports_sensitivity_specificity is None
        assert rec.discloses_demographics is None

    def test_none_summary_fields_are_distinct_from_false(self):
        """`None` = no summary has been read; `False` = the summary was read and
        reports none. Same distinction ADR 0012 drew for the openFDA fields."""
        unread = self._seed_only()
        read = self._seed_only(reports_sensitivity_specificity=False, discloses_demographics=False)
        assert unread.reports_sensitivity_specificity is None
        assert read.reports_sensitivity_specificity is False
        assert unread.reports_sensitivity_specificity != read.reports_sensitivity_specificity
        assert unread.discloses_demographics != read.discloses_demographics

    def test_confirmed_flag_defaults_to_unreviewed(self):
        """None means 'no human/LLM has confirmed yet' -- distinct from False."""
        assert self._valid().mortality_confirmed_flag is None

    @pytest.mark.parametrize("bad", [-0.1, 1.5])
    def test_sensitivity_must_be_a_proportion(self, bad):
        with pytest.raises(ValueError):
            self._valid(sensitivity=bad)

    def test_confirmation_requires_a_review_method(self):
        """An audit trail is the point: a confirmed flag with no provenance is invalid."""
        with pytest.raises(ValueError, match="review_method"):
            self._valid(mortality_confirmed_flag=True)

    def test_confirmation_with_review_method_is_valid(self):
        rec = self._valid(
            mortality_confirmed_flag=True,
            mortality_review_method="human",
            mortality_relevance_type="event_prediction",
        )
        assert rec.mortality_confirmed_flag is True

    def test_a_confirmed_device_needs_a_relevance_type(self):
        """ADR 0024: "relevant" alone does not say how."""
        with pytest.raises(ValueError, match="mortality_relevance_type"):
            self._valid(mortality_confirmed_flag=True, mortality_review_method="human")

    @pytest.mark.parametrize("confirmed", [False, None])
    def test_only_a_confirmed_device_may_carry_a_relevance_type(self, confirmed):
        with pytest.raises(ValueError, match="mortality_relevance_type"):
            self._valid(
                mortality_confirmed_flag=confirmed,
                mortality_review_method="human",
                mortality_relevance_type="risk_marker",
            )

    def test_the_relevance_type_is_a_closed_set(self):
        with pytest.raises(ValueError, match="mortality_relevance_type"):
            self._valid(
                mortality_confirmed_flag=True,
                mortality_review_method="human",
                mortality_relevance_type="diagnosis",
            )


class TestLeadRecord:
    """One movement worth a curator's look (ADR 0016/0017), as stored in
    `gold_device_leads`. Generated Spark schema like every other model."""

    def _lead(self, **overrides):
        base = {
            "detected_at": dt.datetime(2026, 10, 5, 9, 0),
            "prev_snapshot_id": "snapA",
            "curr_snapshot_id": "snapB",
            "prev_version": 1,
            "curr_version": 3,
            "submission_number": "K700",
            "movement": "added",
            "categories": ["new_submission", "cardiometabolic"],
            "device_name": "HeartRisk AI",
            "decision_date": dt.date(2026, 9, 30),
            "pathway": "510k",
            "specialty_category": "cardiovascular",
            "specialty_panel": "Cardiovascular",
            "product_code": "QIH",
            "signal_new_submission": True,
            "signal_cardiometabolic": True,
            "signal_mortality_language": False,
            "source_url": "https://example.org/K700",
        }
        base.update(overrides)
        return schemas.LeadRecord(**base)

    def test_a_valid_lead_round_trips(self):
        lead = self._lead()
        assert lead.categories == ["new_submission", "cardiometabolic"]
        assert lead.changed_fields == []
        assert lead.signal_life_sustaining is None  # not enriched, not "no"

    def test_movement_is_constrained(self):
        with pytest.raises(ValueError):
            self._lead(movement="moved")

    def test_a_lead_needs_at_least_one_category(self):
        """A row with no reason to be a lead is noise in a triage surface."""
        with pytest.raises(ValueError, match="categor"):
            self._lead(categories=[])

    def test_an_unknown_category_is_rejected(self):
        """A deferred category (foundation-model) must not be smuggled in."""
        with pytest.raises(ValueError, match="foundation_model"):
            self._lead(categories=["foundation_model"])

    def test_pccp_is_a_live_category_with_an_optional_signal(self):
        """ADR 0020: has_pccp is populated (ADR 0019), so PCCP is live. The signal
        is None when no Summary was read -- unknown, not "no PCCP"."""
        lead = self._lead(categories=["new_submission", "pccp"], signal_pccp=True)
        assert lead.signal_pccp is True
        assert self._lead().signal_pccp is None

    def test_there_is_no_foundation_model_column(self):
        """ADR 0016: no source populates it yet, so no column pretends to."""
        names = set(schemas.LeadRecord.model_fields)
        assert not {n for n in names if "foundation" in n}

    def test_the_spark_mirror_types(self):
        fields = {f.name: f for f in spark_schema_for(schemas.LeadRecord).fields}
        assert isinstance(fields["detected_at"].dataType, TimestampType)
        assert isinstance(fields["prev_version"].dataType, LongType)
        assert isinstance(fields["categories"].dataType, ArrayType)
        assert fields["signal_life_sustaining"].nullable is True
        assert fields["signal_pccp"].nullable is True
        assert fields["submission_number"].nullable is False


class TestCompanyRecord:
    def test_valid_record(self):
        rec = CompanyRecord(
            resolved_name="Abbott Laboratories",
            raw_name_variants=["Abbott", "Abbott Labs"],
            cumulative_device_count=12,
        )
        assert rec.acquisition_history == []
        assert rec.current_parent is None

    def test_device_count_cannot_be_negative(self):
        with pytest.raises(ValueError):
            CompanyRecord(resolved_name="X", cumulative_device_count=-1)


@pytest.mark.spark
class TestSparkInterop:
    """The generated schemas must actually work as Spark schemas."""

    def test_device_rows_land_in_a_typed_delta_table(self, spark, lakehouse):
        from registry import tables

        rec = DeviceRecord(
            submission_number="K243456",
            device_name="CaRi-Heart",
            applicant_raw="Caristo Diagnostics Ltd",
            decision_date=dt.date(2024, 11, 1),
            pathway="510k",
            specialty_panel="Radiology",
            specialty_category="cardiovascular",
            product_code="QIH",
            device_class="II",
            has_pccp=False,
            cybersecurity_statement_present=True,
            source_url="https://example.org/K243456",
            source_snapshot_id="b1efeb680371f44c",
        )
        df = spark.createDataFrame([rec.model_dump()], schema=spark_schema_for(DeviceRecord))
        tables.write_table(df, lakehouse, "silver_devices", mode="overwrite")

        back = tables.read_table(spark, lakehouse, "silver_devices")
        assert back.count() == 1
        row = back.first()
        assert row["submission_number"] == "K243456"
        assert row["decision_date"] == dt.date(2024, 11, 1)
