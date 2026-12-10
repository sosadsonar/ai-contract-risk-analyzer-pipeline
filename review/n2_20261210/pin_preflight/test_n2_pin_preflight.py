import copy
import unittest

from n2_pin_preflight import compare_pins, proposed_overlay


class PinPreflightTests(unittest.TestCase):
    def setUp(self):
        self.facts = {"clause_prompt": "new-clause", "risk_prompt": "risk", "data_submodule_commit": "current-gitlink",
                      "corpora": {"runtime_v1_approved": {"release_status": "APPROVED", "files_sha256": {"manifest.yaml": "v1"}},
                                  "candidate_v2_draft": {"release_status": "DRAFT", "files_sha256": {"manifest.yaml": "reference192"}},
                                  "n2_authorized_dev": {"release_status": "DRAFT", "provisions_count": 191, "edges_count": 71,
                                                        "files_sha256": {"manifest.yaml": "dev191"}}},
                      "schemas_sha256": {"result.json": "schema"}}
        self.good = {"runtime_versions": {"clause_prompt_pin": "new-clause", "risk_prompt_pin": "risk"},
                     "data_submodule_commit": "current-gitlink", "corpora": copy.deepcopy(self.facts["corpora"]),
                     "schemas_sha256": {"result.json": "schema"}}

    def test_stale_prompt_gitlink_and_absent_dev_view_are_separate_findings(self):
        old = copy.deepcopy(self.good)
        old["runtime_versions"]["clause_prompt_pin"] = "old-clause"
        old["data_submodule_commit"] = "other-gitlink"
        del old["corpora"]["n2_authorized_dev"]
        self.assertEqual({x["code"] for x in compare_pins(old, self.facts)},
                         {"CLAUSE_PROMPT_MISMATCH", "DATA_GITLINK_MISMATCH", "AUTHORIZED_DEV_VIEW_MISSING"})

    def test_exact_metadata_match_is_only_technical_consistency(self):
        self.assertEqual(compare_pins(self.good, self.facts), [])
        proposal = proposed_overlay(self.good, self.facts)
        self.assertEqual(proposal["status"], "PROPOSAL_NOT_INSTALLED_OR_APPROVED")
        self.assertEqual(proposal["HOLD_RUNTIME"], 16)
        self.assertEqual(proposal["C6"], "OPEN")

    def test_approved_runtime_and_schemas_must_not_silently_change(self):
        bad = copy.deepcopy(self.good)
        bad["corpora"]["runtime_v1_approved"]["files_sha256"]["manifest.yaml"] = "wrong"
        bad["schemas_sha256"] = {}
        self.assertEqual({x["code"] for x in compare_pins(bad, self.facts)},
                         {"RUNTIME_V1_MISMATCH", "SCHEMA_HASHES_MISMATCH"})

    def test_dev191_cannot_be_promoted_to_approved(self):
        bad = copy.deepcopy(self.good)
        bad["corpora"]["n2_authorized_dev"]["release_status"] = "APPROVED"
        self.assertIn("AUTHORIZED_DEV_VIEW_MISMATCH", {x["code"] for x in compare_pins(bad, self.facts)})

    def test_proposal_does_not_mutate_inputs_or_drop_reference_corpus(self):
        original = copy.deepcopy(self.good)
        proposal = proposed_overlay(self.good, self.facts)
        self.assertEqual(self.good, original)
        self.assertEqual(proposal["proposed_ev07"]["corpora"]["candidate_v2_draft"], self.good["corpora"]["candidate_v2_draft"])
        self.assertEqual(proposal["proposed_ev07"]["corpora"]["runtime_v1_approved"], self.good["corpora"]["runtime_v1_approved"])


if __name__ == "__main__":
    unittest.main()
