"""The builder's evaluator env must equal the campaign case defaults (not a copied literal)."""
import importlib.util
import json
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location('evaluator_env', Path(__file__).parent / 'evaluator_env.py')
env = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(env)

EVALUATOR = [('NS_EVALUATOR_WINDOW_LEVERS', 'all'),
             ('NS_CONSUMER_PASS_PREREAD', 'true'), ('NS_EVALUATOR_ORDER', 'oldest-first'),
             ('NS_EVAL_FEWER_ROUNDTRIPS', '1'), ('NS_CONSUMER_ONE_SELECT', 'true'),
             ('NS_EVAL_RESIDENT_WORKING_SET', 'on'), ('NS_EVAL_ENCODE_DELTA', 'on'),
             ('NS_EVAL_CANONICAL_PREPASS', '1')]


def manifest(evaluator=EVALUATOR):
    pairs = lambda rows: [{'name': n, 'value': v} for n, v in rows]
    return {'standard': {'caseDefaults': {'binding': {'roleEnv': {
        'api': [], 'evaluator': pairs(evaluator), 'realtime': []}}}}}


class EvaluatorEnv(unittest.TestCase):
    def test_inputs_equal_campaign_defaults(self):
        m = manifest()
        self.assertEqual(env.binding_inputs(m)['roleEnv'], m['standard']['caseDefaults']['binding']['roleEnv'])

    def test_follows_manifest_changes(self):
        m = manifest(EVALUATOR[:2])
        self.assertEqual([e['name'] for e in env.binding_inputs(m)['roleEnv']['evaluator']], [n for n, _ in EVALUATOR[:2]])

    def test_no_resident_limit_or_memory_literals(self):
        inputs = env.binding_inputs(manifest())
        self.assertNotIn('evaluatorMemory', inputs)
        self.assertEqual(set(env.evaluator_resources('250m')['requests']), {'cpu', 'ephemeral-storage'})
        bad = manifest(EVALUATOR + [('NS_EVALUATOR_RESIDENT_MAX', '96')])
        with self.assertRaises(env.Mismatch):
            env.binding_inputs(bad)

    def test_api_may_carry_no_settings(self):
        m = manifest()
        self.assertEqual(env.binding_inputs(m)['roleEnv']['api'], [])

    def test_empty_evaluator_refused(self):
        with self.assertRaises(env.Mismatch):
            env.binding_inputs(manifest([]))

    def test_missing_defaults_refused(self):
        with self.assertRaises(env.Mismatch):
            env.binding_inputs({'standard': {}})


if __name__ == '__main__':
    unittest.main()
