import json
import tempfile
import unittest
from pathlib import Path

from utils.literature_workflow import (
    audit_extraction,
    audit_quantities,
    build_evidence_queries,
    build_literature_workflow,
    discover_related_documents,
    extract_metadata,
)
from utils.paper_tools import search_markdown


class LiteratureWorkflowTests(unittest.TestCase):
    def test_build_workflow_writes_traceable_handoff_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "paper.md"
            supplement = root / "paper-supplement.pdf"
            images = root / "images"
            images.mkdir()
            (images / "figure-1.png").write_bytes(b"png-data")
            (root / "cover.svg").write_text("<svg/>", encoding="utf-8")
            output = root / "output"
            source.write_text(
                "# A traceable paper\n"
                "DOI: 10.1234/example.1\n\n"
                "# Abstract\nWe test a Raman spectroscopy workflow.\n\n"
                "# Methods\nThe sample was measured by Raman spectroscopy at 300 K.\n\n"
                f"# Results\n![Cover]({(root / 'cover.svg').resolve()})\n"
                "![Raman result](images/figure-1.png)\n"
                "Fig. 1 | Raman spectrum.\n"
                "The Raman peak shifted by 4 cm-1 and the result was reproducible.\n\n"
                "# Conclusion\nThe measurement supports the proposed mechanism.\n",
                encoding="utf-8",
            )
            supplement.write_bytes(b"%PDF-test")

            result = build_literature_workflow(
                markdown_path=source,
                source_path=source,
                project_root=root,
                output_dir=output,
                custom_queries=["sample measured Raman spectroscopy"],
                include_default_queries=False,
                top_k=3,
                chunk_chars=600,
            )

            self.assertEqual(result["schema_version"], 4)
            figures = {item["path"]: item for item in result["artifacts"]["figure_assets_metadata"]}
            self.assertEqual(figures["images/figure-1.png"]["figure_context"]["caption_excerpt"],
                             "Fig. 1 | Raman spectrum.")
            self.assertNotIn("figure_context", figures["cover.svg"])
            self.assertEqual(result["metadata"]["dois"], ["10.1234/example.1"])
            self.assertEqual(result["evidence"][0]["results"][0]["heading"], "Methods")
            self.assertEqual(result["related_documents"][0]["role"], "supplementary_candidate")
            self.assertTrue(
                (output / result["artifacts"]["workflow_manifest_path"]).is_file()
            )
            self.assertIn("retrieval", result["quality_dimensions"])
            self.assertIn("synthesis_readiness", result)
            self.assertTrue(result["evidence_registry"])
            self.assertIn(
                "support_span_exposure",
                {item["gate"] for item in result["synthesis_readiness"]["gates"]},
            )
            self.assertIn("required_claim_fields", result["claim_ledger_contract"])
            self.assertTrue(
                (output / result["artifacts"]["document_manifest_path"]).is_file()
            )
            self.assertTrue((output / result["artifacts"]["evidence_report_path"]).is_file())
            self.assertEqual(result["source"]["markdown_path"], "paper.md")
            self.assertTrue((output / "images" / "figure-1.png").is_file())
            self.assertTrue((output / "cover.svg").is_file())
            bundle_manifest = json.loads(
                (output / "bundle.manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(bundle_manifest["contract"], "total-pipe.paperworkflow-v4")
            self.assertEqual(bundle_manifest["entrypoint"], "workflow.json")
            self.assertIn(
                "figure_asset",
                {item["role"] for item in bundle_manifest["files"]},
            )
            for publishable in (
                output / "workflow.json",
                output / "document.manifest.json",
                output / "evidence.md",
                output / "bundle.manifest.json",
                output / "paper.md",
            ):
                self.assertNotIn(
                    str(root.resolve()),
                    publishable.read_text(encoding="utf-8"),
                )
            persisted = json.loads((output / "workflow.json").read_text(encoding="utf-8"))
            self.assertEqual(persisted["workflow_id"], result["workflow_id"])
            self.assertIn("line ranges", persisted["handoff"]["instruction"])

    def test_audit_marks_unusable_short_ocr_for_review(self):
        audit = audit_extraction("broken \ufffd text", chunk_count=1)
        codes = {warning["code"] for warning in audit["warnings"]}
        self.assertEqual(audit["readiness"], "blocked")
        self.assertIn("document_too_short", codes)
        self.assertIn("no_headings", codes)
        self.assertIn("replacement_characters_high", codes)

    def test_title_extraction_skips_layout_boilerplate(self):
        metadata = extract_metadata(
            "# ARTICLE TYPE\n\n# A Real Scientific Paper Title\n\n# 1 Introduction\nText.",
            Path("full.md"),
        )
        self.assertEqual(metadata["title_guess"], "A Real Scientific Paper Title")

    def test_default_and_custom_queries_are_addressable(self):
        queries = build_evidence_queries(["coercive field"], include_defaults=True)
        self.assertEqual(queries[0]["query_id"], "objective")
        self.assertEqual(queries[-1]["query_id"], "custom-01")
        self.assertEqual(queries[-1]["query"], "coercive field")

    def test_same_intent_queries_rank_their_own_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "paper.md"
            transport = "Electron injection from the source limits current in the thicker region."
            inverter = "The quinary inverter displays five distinct output voltage plateaus."
            source.write_text(f"# Results\n\n{transport}\n\n{inverter}\n", encoding="utf-8")
            workflow = build_literature_workflow(
                markdown_path=source,
                source_path=source,
                project_root=root,
                output_dir=root / "out",
                custom_queries=[
                    {"query": "electron injection source thicker region", "intent": "key_results"},
                    {"query": "quinary inverter output voltage plateaus", "intent": "key_results"},
                ],
                include_default_queries=True,
            )

            groups = {group["query_id"]: group for group in workflow["evidence"]}
            registry = {item["evidence_id"]: item for item in workflow["evidence_registry"]}
            for query_id, sentence in (("custom-01", transport), ("custom-02", inverter)):
                with self.subTest(query_id=query_id):
                    group = groups[query_id]
                    self.assertTrue(group["results"])
                    first_evidence = registry[group["results"][0]["evidence_ids"][0]]
                    self.assertEqual(first_evidence["text"], sentence)
                    self.assertEqual(group["canonical_query_id"], query_id)
                    self.assertIn(query_id, first_evidence["query_ids"])

    def test_query_deduplication_respects_declared_intent(self):
        queries = build_evidence_queries(
            [
                {"query": "Inverter plateaus", "intent": "key_results"},
                {"query": " inverter   plateaus ", "intent": "key_results"},
                {"query": "inverter plateaus", "intent": "general"},
            ],
            include_defaults=False,
        )
        self.assertEqual(
            [(query["query_id"], query["intent"]) for query in queries],
            [("custom-01", "key_results"), ("custom-03", "general")],
        )

    def test_chinese_sample_question_is_expanded_and_ranks_methods(self):
        markdown = (
            "# Methods\n"
            "PS nanoparticles were synthesized by emulsion polymerization, then printed and cured.\n\n"
            "# Data availability\nAll performance data are available in the paper."
        )
        query = build_evidence_queries(
            ["样品如何制备？样品制备方法、合成流程"], include_defaults=False
        )[0]
        results = search_markdown(
            markdown,
            query["expanded_query"],
            intent=query["intent"],
        )
        self.assertEqual(query["intent"], "sample_preparation")
        self.assertTrue(query["language_bridge_applied"])
        self.assertEqual(results[0]["heading"], "Methods")

    def test_key_results_deprioritize_data_availability(self):
        markdown = (
            "# Results\nThe device achieves high stability and 98 percent yield.\n\n"
            "# Data availability\nAll performance data and results are available."
        )
        query = build_evidence_queries(
            ["Key results and performance data"], include_defaults=False
        )[0]
        results = search_markdown(
            markdown,
            query["expanded_query"],
            intent=query["intent"],
        )
        self.assertEqual(results[0]["heading"], "Results")
        self.assertNotIn("Data availability", {item["heading"] for item in results})

    def test_related_documents_require_a_filename_relationship(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "Li.pdf"
            source.write_bytes(b"main")
            (root / "Li-supplement.pdf").write_bytes(b"supp")
            (root / "e1.pdf").write_bytes(b"unrelated")
            nested = root / "4668"
            nested.mkdir()
            (nested / "other.pdf").write_bytes(b"unrelated")

            related = discover_related_documents(source, root)

            self.assertEqual([Path(item["path"]).name for item in related], ["Li-supplement.pdf"])
            self.assertEqual(related[0]["match_reason"], "supplement_filename")

    def test_explicit_supplement_pairs_an_unrelated_filename_without_guessing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "cus.pdf"
            supplement = root / "1-s2.0-S2095927326000691-mmc1.pdf"
            source.write_bytes(b"main")
            supplement.write_bytes(b"supplement")
            self.assertEqual(discover_related_documents(source, root), [])

            related = discover_related_documents(
                source, root, supplementary_paths=[supplement, supplement.name]
            )
            self.assertEqual(len(related), 1)
            self.assertEqual(related[0]["path"], supplement.name)
            self.assertEqual(related[0]["role"], "supplementary_candidate")
            self.assertEqual(related[0]["match_reason"], "explicit_supplementary_path")

            with self.assertRaisesRegex(ValueError, "primary source directory"):
                discover_related_documents(source, root, supplementary_paths=[root.parent / "outside.pdf"])

    def test_custom_queries_replace_generic_defaults_when_option_is_omitted(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "paper.md"
            source.write_text(
                "# Results\nThe reported result has a measured step height.\n"
                "Supplementary Information describes the measurement.\n"
                "# Supplementary source: unlinked-mmc1.pdf\n"
                "The supplementary measurement records an instrument noise floor.\n",
                encoding="utf-8",
            )
            supplement = root / "unlinked-mmc1.pdf"
            supplement.write_bytes(b"supplement")
            workflow = build_literature_workflow(
                markdown_path=source,
                source_path=source,
                project_root=root,
                output_dir=root / "bundle",
                custom_queries=["Measured step height and instrument noise"],
                supplementary_paths=[supplement],
            )
            self.assertEqual([item["query_id"] for item in workflow["evidence"]], ["custom-01"])
            self.assertEqual(workflow["source_dependencies"]["dependencies"][0]["availability"], "unindexed")
            self.assertEqual(workflow["source_dependencies"]["unindexed_required_count"], 1)
            self.assertEqual(workflow["source_dependencies"]["readiness"], "review")
            self.assertEqual(workflow["related_documents"][0]["path"], supplement.name)
            self.assertNotIn(str(root.resolve()), (root / "bundle" / "workflow.json").read_text(encoding="utf-8"))

            indexed = build_literature_workflow(
                markdown_path=source,
                source_path=source,
                project_root=root,
                output_dir=root / "indexed-bundle",
                custom_queries=["Measured step height and instrument noise"],
                supplementary_paths=[supplement],
                supplementary_content_included=True,
            )
            self.assertEqual(indexed["source_dependencies"]["missing_required_count"], 0)
            self.assertEqual(indexed["source_dependencies"]["unindexed_required_count"], 0)
            self.assertEqual(indexed["source_dependencies"]["dependencies"][0]["availability"], "available")
            self.assertNotEqual(workflow["workflow_id"], indexed["workflow_id"])

    def test_quantity_audit_preserves_differing_temperature_ranges(self):
        audit = audit_quantities(
            "The hotplate ranged from 50 to 250 °C.\n"
            "The figure reports stability from -18 to 240 °C."
        )
        self.assertEqual(audit["readiness"], "review")
        self.assertEqual(len(audit["temperature_ranges"]), 2)
        self.assertEqual(audit["warnings"][0]["code"], "multiple_temperature_ranges")


if __name__ == "__main__":
    unittest.main()
