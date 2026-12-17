"""The private registry comes from NS_QUAL_REGISTRY (registry_env.py): cases and templates name it, none carries the value."""
import os
from pathlib import Path
import subprocess
import unittest
from unittest import mock

import case_file
import paid_launcher
import registry_env

HERE = Path(__file__).resolve().parent
TOKEN = registry_env.TOKEN


class RegistryEnv(unittest.TestCase):
    def test_cases_and_templates_name_the_variable_and_carry_no_registry_namespace(self):
        files = subprocess.run(['git', 'grep', '-lE', 'registry[.]digitalocean[.]com/[a-z0-9]', '--', '.'], cwd=HERE, capture_output=True, text=True).stdout.split()
        self.assertEqual(files, [])
        self.assertIn(TOKEN, (HERE / 'paid-launcher/prepull-template.json').read_text())

    def test_set_the_references_resolve_to_the_value(self):
        with mock.patch.dict(os.environ, {registry_env.VARIABLE: 'registry.example.invalid/lab'}):
            case = case_file.read(HERE / 'rehearsal-cases/requal-cut-c-20261209.json')
            self.assertTrue(case['pins']['controllerImage'].startswith('registry.example.invalid/lab/nightscout-mt-qualification@sha256:'))
            self.assertNotIn(TOKEN, str(case))
            self.assertTrue(paid_launcher.controller_reference('sha256:' + '0' * 64).startswith('registry.example.invalid/lab/nightscout-mt-qualification@'))

    def test_unset_or_malformed_a_case_naming_it_refuses_before_any_action(self):
        for value in (None, '', 'no spaces/allowed', 'bare'):
            env = {k: v for k, v in os.environ.items() if k != registry_env.VARIABLE}
            if value is not None:
                env[registry_env.VARIABLE] = value
            with mock.patch.dict(os.environ, env, clear=True):
                with self.assertRaisesRegex(case_file.CaseError, 'NS_QUAL_REGISTRY_UNSET'):
                    case_file.load(HERE / 'rehearsal-cases/requal-cut-c-20261209.json')
                with self.assertRaisesRegex(case_file.CaseError, 'NS_QUAL_REGISTRY_UNSET'):
                    paid_launcher.load_case(str(HERE / 'rehearsal-cases/requal-cut-c-20261209.json'))
                with self.assertRaises(paid_launcher.Refused):
                    paid_launcher.controller_reference('sha256:' + '0' * 64)

    def test_the_pull_secret_name_takes_the_last_path_segment(self):
        self.assertEqual(registry_env.expand('registry-${NS_QUAL_REGISTRY_NAMESPACE}', {registry_env.VARIABLE: 'h.example/ns1'}), 'registry-ns1')

    def test_a_file_that_names_no_registry_needs_no_variable(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(registry_env.expand('{"a": 1}'), '{"a": 1}')


if __name__ == '__main__':
    unittest.main()
