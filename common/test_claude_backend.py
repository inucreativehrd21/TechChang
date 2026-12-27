import json
from types import SimpleNamespace
from unittest import mock

from django.core import mail
from django.test import SimpleTestCase

from common.services import claude


def cli_result(result='답변', *, returncode=0, is_error=False, subtype='success'):
    payload = {'type': 'result', 'subtype': subtype, 'is_error': is_error, 'result': result,
               'usage': {'input_tokens': 10, 'output_tokens': 3}}
    return SimpleNamespace(returncode=returncode, stdout=json.dumps(payload), stderr='')


def cli_env(**extra):
    env = {'CLAUDE_BACKEND': 'cli', 'CLAUDE_CLI_BIN': '/usr/bin/claude', 'ANTHROPIC_API_KEY': 'sk-ant-test',
           'AI_FALLBACK_BACKEND': '', 'AI_ALLOW_PAID_API': 'false', 'CLAUDE_CLI_FALLBACK': 'false'}
    env.update(extra)
    return mock.patch.dict('os.environ', env)


class CliBackendTests(SimpleTestCase):
    def setUp(self):
        claude._fallback_alerted = False
    def test_cli_answer_is_returned_without_touching_api(self):
        with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=cli_result('서울')) as run, \
                mock.patch('common.services.claude._get_client') as client:
            out = claude.ask('수도는?', system='페르소나', model=claude.ClaudeModel.SONNET_5_5)
        self.assertEqual(out, '서울')
        client.assert_not_called()
        cmd = run.call_args.args[0]
        self.assertIn('--system-prompt', cmd)
        self.assertEqual(cmd[cmd.index('--model') + 1], 'claude-sonnet-5-5')
        self.assertEqual(run.call_args.kwargs['input'], '수도는?')

    def test_effort_is_passed_to_cli_only_when_requested(self):
        for provider in (None, 'claude'):
            with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=cli_result()) as run, \
                    mock.patch('common.services.subscriptions._invoke', side_effect=lambda _p, primary, *_a: primary()[0]):
                claude.ask('q', provider=provider, reasoning_effort='high')
                claude.ask('q', provider=provider)
            first, second = (c.args[0] for c in run.call_args_list)
            self.assertEqual(first[first.index('--effort') + 1], 'high')
            self.assertNotIn('--effort', second)

    def test_api_key_is_never_passed_to_cli(self):
        # 키가 보이면 CLI 가 구독 대신 API 로 과금한다
        with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=cli_result()) as run:
            claude.ask('q')
        self.assertNotIn('ANTHROPIC_API_KEY', run.call_args.kwargs['env'])

    def test_usage_limit_falls_back_to_api_and_alerts_once(self):
        limited = cli_result('Claude AI usage limit reached', returncode=1, is_error=True)
        api = mock.Mock()
        api.messages.create.return_value = SimpleNamespace(content=[SimpleNamespace(type='text', text='API답')])
        with cli_env(AI_ALLOW_PAID_API='true', CLAUDE_CLI_FALLBACK='true'), mock.patch('common.services.claude.subprocess.run', return_value=limited), \
                mock.patch('common.services.claude._get_client', return_value=api), \
                self.settings(ADMINS=[('Admin', 'admin@example.com')]):
            with claude.track_calls() as calls:
                self.assertEqual(claude.ask('q'), 'API답')
                claude.ask('q2')
        self.assertEqual(len(mail.outbox), 1)  # 같은 작업 안의 두 번째 폴백은 메일 생략
        self.assertIn('API 폴백 발생', mail.outbox[0].subject)
        self.assertIn('usage limit reached', mail.outbox[0].body)
        self.assertEqual([c['backend'] for c in calls], ['api', 'api'])
        self.assertTrue(all(c['fallback'] for c in calls))

    def test_tracker_records_cli_calls(self):
        with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=cli_result()):
            with claude.track_calls() as calls:
                claude.ask('q')
        self.assertEqual(calls[0]['backend'], 'cli')
        self.assertEqual(calls[0]['input_tokens'], 10)
        self.assertEqual(calls[0]['fallback'], '')
        self.assertEqual(len(mail.outbox), 0)

    def test_cached_tokens_are_recorded_separately(self):
        result = cli_result()
        payload = json.loads(result.stdout)
        payload['usage'].update(cache_read_input_tokens=5000, cache_creation_input_tokens=1000)
        result.stdout = json.dumps(payload)
        with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=result):
            with claude.track_calls() as calls:
                claude.ask('q')
        self.assertEqual(calls[0]['input_tokens'], 10)
        self.assertEqual(calls[0]['cache_read_input_tokens'], 5000)
        self.assertEqual(calls[0]['cache_creation_input_tokens'], 1000)

    def test_fallback_can_be_disabled(self):
        limited = cli_result('', returncode=1, is_error=True)
        with cli_env(CLAUDE_CLI_FALLBACK='false'), \
                mock.patch('common.services.claude.subprocess.run', return_value=limited), \
                mock.patch('common.services.claude._get_client') as client:
            with self.assertRaises(RuntimeError):
                claude.ask('q')
        client.assert_not_called()

    def test_oversized_system_prompt_moves_into_message(self):
        big = '가' * 40_000  # UTF-8 120KB → 인자 상한 초과
        with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=cli_result()) as run:
            claude.ask('본문', system=big)
        self.assertNotIn('--system-prompt', run.call_args.args[0])
        self.assertTrue(run.call_args.kwargs['input'].startswith(big))

    def test_default_backend_is_api(self):
        api = mock.Mock()
        api.messages.create.return_value = SimpleNamespace(content=[SimpleNamespace(type='text', text='ok')])
        with mock.patch.dict('os.environ', {'AI_ALLOW_PAID_API': 'true', 'AI_FALLBACK_BACKEND': ''}, clear=False), \
                mock.patch('common.services.claude.subprocess.run') as run, \
                mock.patch('common.services.claude._get_client', return_value=api):
            import os
            os.environ.pop('CLAUDE_BACKEND', None)
            self.assertEqual(claude.ask('q'), 'ok')
        run.assert_not_called()

    def test_structured_error_array_preserves_usage_limit(self):
        proc = SimpleNamespace(returncode=1, stderr='', stdout=json.dumps({
            'type': 'result', 'is_error': True, 'subtype': 'error_during_execution',
            'errors': ["You've hit your usage limit; resets 2:50am (Asia/Seoul)"],
        }))
        with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=proc):
            with self.assertRaises(claude.CliUnavailable) as cm:
                claude._cli_ask('q', system='', model=claude.DEFAULT_MODEL)
        self.assertEqual(cm.exception.kind, 'limit')
        self.assertIn('2:50am', str(cm.exception))


class CliToolsTests(SimpleTestCase):
    def setUp(self):
        claude._fallback_alerted = False

    def test_no_tools_disables_everything(self):
        with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=cli_result()) as run:
            claude.ask('q')
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[cmd.index('--tools') + 1], '')
        self.assertNotIn('--allowedTools', cmd)

    def test_web_tools_are_enabled_and_allowed(self):
        with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=cli_result()) as run:
            claude.ask('q', tools=('WebSearch', 'WebFetch'))
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[cmd.index('--tools') + 1], 'WebSearch,WebFetch')
        i = cmd.index('--allowedTools')
        self.assertEqual(cmd[i + 1:i + 3], ['WebSearch', 'WebFetch'])
        # WebFetch 를 열면 내부·메타데이터 주소는 거부 규칙으로 막는다(2026-11-24 운영 확인)
        j = cmd.index('--disallowedTools')
        self.assertIn('WebFetch(domain:169.254.169.254)', cmd[j + 1:])
        self.assertIn('WebFetch(domain:127.0.0.1)', cmd[j + 1:])

    def test_search_only_has_no_fetch_deny_rules(self):
        with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=cli_result()) as run:
            claude.ask('q', tools=('WebSearch',))
        self.assertNotIn('--disallowedTools', run.call_args.args[0])

    def test_unsafe_tools_are_never_enabled(self):
        # 에이전트에게 파일 수정·셸 실행은 열지 않는다
        with cli_env(), mock.patch('common.services.claude.subprocess.run', return_value=cli_result()) as run:
            claude.ask('q', tools=('Bash', 'Edit', 'WebSearch'))
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[cmd.index('--tools') + 1], 'WebSearch')
        self.assertNotIn('Bash', cmd)
        self.assertNotIn('Edit', cmd)


class StandardModelTests(SimpleTestCase):
    def test_default_model_is_sonnet_5_5(self):
        self.assertEqual(str(claude.DEFAULT_MODEL), 'claude-sonnet-5-5')

    def test_empty_api_answer_is_retried_with_bigger_budget(self):
        calls = []

        def fake(prompt, *, system, model, max_tokens):
            calls.append(max_tokens)
            return ('' if len(calls) == 1 else '본문'), {}
        with mock.patch.dict('os.environ', {'CLAUDE_BACKEND': 'api', 'AI_ALLOW_PAID_API': 'true', 'AI_FALLBACK_BACKEND': ''}), \
                mock.patch('common.services.claude._api_ask', side_effect=fake):
            self.assertEqual(claude.ask('q', max_tokens=3000), '본문')
        self.assertEqual(calls, [3000, 6000])
