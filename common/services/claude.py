"""
테크창 Claude API 공용 클라이언트

프로젝트 어디서든 Claude를 호출할 때 이 모듈을 사용합니다.

사용 예시:
    from common.services.claude import ask, ask_stream

    # 단순 텍스트 생성
    reply = ask("파이썬의 장점을 설명해줘")

    # 시스템 프롬프트 + 모델 지정
    reply = ask(
        prompt="이 Q&A에 답변해줘: ...",
        system="당신은 HRD 전문가입니다.",
        model=ClaudeModel.SONNET_5_5,
    )

    # 스트리밍 (제너레이터)
    for chunk in ask_stream("긴 칼럼을 작성해줘"):
        print(chunk, end="", flush=True)
"""
from __future__ import annotations

import contextvars
import json
import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager
from enum import Enum
from typing import Generator

from django.conf import settings

from . import subscriptions
from .cli_errors import ProviderUnavailable

logger = logging.getLogger(__name__)


class ClaudeModel(str, Enum):
    """사용 가능한 Claude 모델 목록. (str 믹스인으로 Python 3.10 호환)"""
    # 사이트 전체 표준 모델(2026-10-09 운영자 결정: 4.x 모델을 모두 Sonnet 5.5 로 통일).
    # thinking 이 기본 adaptive 로 켜지고 effort 기본값이 high 라, 출력 예산이 작으면 본문이
    # 비어 돌아올 수 있다 — ask() 가 빈 응답이면 예산을 늘려 한 번 더 부른다.
    SONNET_5_5 = 'claude-sonnet-5-5'
    SONNET_5_6 = 'claude-sonnet-5-6'   # 연구실 집필·검증(office.model_router)
    OPUS_5_5 = 'claude-opus-5-5'
    # ── 이하 구버전: 코드에서 더 쓰지 않는다(기록·비교용으로만 남김)
    SONNET_5 = 'claude-sonnet-5'
    SONNET = 'claude-sonnet-4-6'
    HAIKU  = 'claude-haiku-4-5-20251001'
    OPUS   = 'claude-opus-4-8'

    def __str__(self):
        return self.value


DEFAULT_MODEL = ClaudeModel.SONNET_5_5


def _get_client():
    """Anthropic 클라이언트를 반환. API 키가 없으면 RuntimeError."""
    if not subscriptions.paid_api_allowed():
        raise RuntimeError('유료 AI API 호출이 차단되어 있어요(AI_ALLOW_PAID_API=false).')
    try:
        import anthropic
    except ImportError:
        raise RuntimeError(
            'anthropic 패키지가 설치되어 있지 않습니다.\n'
            'pip install "anthropic>=0.40.0" 를 실행하세요.'
        )

    api_key = getattr(settings, 'ANTHROPIC_API_KEY', '') or os.environ.get('ANTHROPIC_API_KEY', '')
    if not api_key:
        raise RuntimeError(
            'ANTHROPIC_API_KEY가 설정되지 않았습니다.\n'
            '.env 파일에 ANTHROPIC_API_KEY=sk-ant-... 를 추가하세요.'
        )

    return anthropic.Anthropic(api_key=api_key)


def ask(
    prompt: str,
    *,
    system: str = '',
    model: ClaudeModel | str = DEFAULT_MODEL,
    max_tokens: int = 2048,
    timeout: int | None = None,
    tools: tuple = (),
    output_schema: dict | None = None,
    allow_codex: bool = True,
    provider: str | None = None,
    reasoning_effort: str | None = None,
) -> str:
    """
    Claude에게 단일 질문을 보내고 응답 문자열을 반환합니다.

    Args:
        prompt:     사용자 메시지
        system:     시스템 프롬프트 (선택)
        model:      ClaudeModel 열거형 또는 모델 ID 문자열
        max_tokens: 최대 출력 토큰 수

    Returns:
        Claude의 응답 텍스트

    Raises:
        RuntimeError: API 키 미설정 또는 anthropic 패키지 없음

    CLAUDE_BACKEND=cli 이면 Claude Code 구독으로 먼저 보낸다.
    AI_FALLBACK_BACKEND=codex_cli 이면 사용량 한도 때 Codex 구독으로만 전환한다.
    유료 API는 기본 차단하며, 구독 폴백 선택 중에는 어떤 설정으로도 호출하지 않는다.
    호출마다 경로·시간·토큰을 track_calls() 기록기에 남기고, 폴백은 관리자에게 메일로 알린다.
    tools: CLI 경로에서만 켜는 Claude Code 내장 도구(예: ('WebSearch', 'WebFetch')).
           API 폴백에서는 쓰지 않는다 — 웹 검색은 API 에서 별도 과금이라 비용 정책상 막는다.
    reasoning_effort: Claude CLI(--effort)와 provider='codex' 에 적용. API 경로와 한도 폴백에는 쓰지 않는다.
    """
    rec = {'model': str(model), 'requested_model': str(model), 'requested_provider': provider or 'claude',
           'reasoning_effort': reasoning_effort, 'attempts': [],
           'backend': '', 'seconds': 0.0, 'fallback': '', 'error': '',
           'input_tokens': None, 'output_tokens': None, 'tags': dict(_call_tags.get()), 'tools': list(tools),
           # 보낸 프롬프트 크기 — 입력 토큰이 이보다 훨씬 크면 도구 결과(웹 열람)가 맥락을 불린 거예요(토큰 관찰)
           'prompt_chars': len(prompt or '') + len(system or '')}
    started = time.monotonic()
    allow_codex = allow_codex and _codex_allowed.get()
    # 기본값이 아닐 때만 넘긴다 — 기존 호출·테스트의 _cli_ask(prompt, system=, model=) 형태를 유지
    cli_extra = {'timeout': timeout} if timeout else {}
    if tools:
        cli_extra['tools'] = tuple(tools)
    if reasoning_effort:
        cli_extra['effort'] = reasoning_effort
    try:
        if provider is not None:
            if provider == 'codex' and not allow_codex:
                raise RuntimeError('이 요청은 Codex 제공자를 사용할 수 없어요.')
            return subscriptions.ask_direct(
                provider, lambda: _cli_ask(prompt, system=system, model=model, **cli_extra),
                prompt, system=system, model=model, timeout=timeout, tools=tuple(tools), record=rec,
                reasoning_effort=reasoning_effort, output_schema=output_schema)
        if subscriptions.enabled():
            try:
                out = subscriptions.ask(
                    lambda: _cli_ask(prompt, system=system, model=model, **cli_extra),
                    prompt, system=system, timeout=timeout, tools=tuple(tools), record=rec,
                    output_schema=output_schema, allow_fallback=allow_codex)
            except Exception as exc:
                rec['fallback'] = str(exc)[:500]
                _alert_fallback(rec, fallback_enabled=False, subscription=True)
                raise
            if rec['backend'] == 'codex_cli':
                _alert_fallback(rec, fallback_enabled=False, subscription=True)
            return out
        if os.environ.get(BACKEND_ENV, 'api').lower() == 'cli':
            try:
                out, usage = _cli_ask(prompt, system=system, model=model, **cli_extra)
                rec.update(backend='cli', **usage)
                return out
            except CliUnavailable as exc:
                rec['fallback'] = str(exc)[:300]
                if os.environ.get(FALLBACK_ENV, 'false').lower() == 'false' or not subscriptions.paid_api_allowed():
                    _alert_fallback(rec, fallback_enabled=False)
                    raise RuntimeError(f'Claude CLI 호출 실패(API 폴백 꺼짐): {exc}') from exc
                logger.warning('claude backend=cli 실패 → api 폴백: %s', exc)
                _alert_fallback(rec, fallback_enabled=True)

        if not subscriptions.paid_api_allowed():
            raise RuntimeError('유료 AI API 호출이 차단되어 있어요. CLAUDE_BACKEND=cli를 확인해 주세요.')
        out, usage = _api_ask(prompt, system=system, model=model, max_tokens=max_tokens)
        if not out.strip() and max_tokens < 32000:
            # adaptive thinking 이 출력 예산을 다 써서 본문이 빈 경우 — 예산을 늘려 한 번 더
            out, usage = _api_ask(prompt, system=system, model=model, max_tokens=min(max_tokens * 2, 32000))
        rec.update(backend='api', **usage)
        return out
    except Exception as exc:
        rec['error'] = f'{type(exc).__name__}: {exc}'[:300]
        raise
    finally:
        rec['seconds'] = round(time.monotonic() - started, 1)
        logger.info('claude backend=%s model=%s %.1fs in=%s out=%s%s', rec['backend'] or 'error', rec['model'],
                    rec['seconds'], rec['input_tokens'], rec['output_tokens'],
                    ' (fallback)' if rec['fallback'] else '')
        with _lock:
            snapshot = list(_trackers)
        for calls, _alert, flt in snapshot:
            if not flt or all(rec['tags'].get(k) == v for k, v in flt.items()):
                calls.append(rec)


def _api_ask(prompt: str, *, system: str, model: ClaudeModel | str, max_tokens: int) -> tuple[str, dict]:
    client = _get_client()

    kwargs = dict(
        model=str(model),
        max_tokens=max_tokens,
        messages=[{'role': 'user', 'content': prompt}],
    )
    if system:
        kwargs['system'] = system

    # 출력이 크면 비스트리밍 요청이 10분 제한에 걸린다 → 스트리밍으로 받아 이어 붙인다
    if max_tokens > 8000:
        parts = []
        with client.messages.stream(**kwargs) as stream:
            for chunk in stream.text_stream:
                parts.append(chunk)
        return ''.join(parts), {}

    response = client.messages.create(**kwargs)
    # 최신 모델은 text 앞에 thinking 블록이 올 수 있다 → text 블록만 이어 붙인다
    out = ''.join(
        block.text for block in response.content
        if getattr(block, 'type', '') == 'text'
    )
    usage = getattr(response, 'usage', None)
    return out, {'input_tokens': getattr(usage, 'input_tokens', None),
                 'output_tokens': getattr(usage, 'output_tokens', None)}


# ───────────────────────────── 호출 기록 · 폴백 알림
# 여러 스레드가 동시에 ask() 를 부를 수 있다(office 병렬 단계). 목록 변경·순회는 잠금으로 보호한다.
_trackers: list[tuple[list, bool, dict | None]] = []
_fallback_alerted = False
_subscription_alerted: set[str] = set()
_lock = threading.Lock()
# 호출에 붙는 꼬리표(단계 이름·run_id 등). ContextVar 라 스레드마다 따로 유지된다.
_call_tags: contextvars.ContextVar[dict] = contextvars.ContextVar('claude_call_tags', default={})


@contextmanager
def call_tags(**tags):
    """블록 안의 ask() 기록에 꼬리표를 붙인다 (중첩되면 합쳐진다)."""
    token = _call_tags.set({**_call_tags.get(), **tags})
    try:
        yield
    finally:
        _call_tags.reset(token)


_codex_allowed: contextvars.ContextVar[bool] = contextvars.ContextVar('claude_codex_allowed', default=True)


@contextmanager
def codex_blocked():
    """블록 안의 ask()는 Codex 구독으로 넘기지 않는다 — Claude 한도면 ProviderUnavailable 로 멈춘다.

    연구실 재작성(개편 구조)이 쓴다: 같은 원고를 Claude 와 Codex 가 번갈아 판정하면 기준이 달라 비교가 무의미했다
    (2026-11-30 #75: Claude 팩트체크 확인 필요 0건이던 본문이 30분 뒤 Codex 폴백에서 10건)."""
    token = _codex_allowed.set(False)
    try:
        yield
    finally:
        _codex_allowed.reset(token)


@contextmanager
def track_calls(*, alert: bool = True, filter: dict | None = None):  # noqa: A002 — 호출부 가독성
    """
    블록 안의 ask() 호출 기록을 모은다. 각 항목: model, backend(cli|api|''), seconds,
    fallback(CLI 실패 사유), error, input_tokens, output_tokens, tags.
    alert=False 면 폴백 즉시 알림 메일을 생략한다 — 호출부가 자체 리포트에 담을 때.
    filter 를 주면 꼬리표가 그 값과 모두 일치하는 호출만 모은다 (다른 작업의 동시 호출 제외).
    """
    calls: list[dict] = []
    entry = (calls, alert, filter)
    with _lock:
        _trackers.append(entry)
    try:
        yield calls
    finally:
        with _lock:
            _trackers.remove(entry)


def _alert_fallback(rec: dict, *, fallback_enabled: bool, subscription: bool = False) -> None:
    """CLI 실패를 관리자에게 알린다. 한 프로세스(=cron 작업 1회)에 한 통만 보낸다."""
    global _fallback_alerted
    with _lock:
        if any(not alert for _calls, alert, _flt in _trackers):
            return
        if subscription:
            category = 'success' if rec.get('backend') == 'codex_cli' else 'failure'
            if category in _subscription_alerted:
                return
            _subscription_alerted.add(category)
        else:
            if _fallback_alerted:
                return
            _fallback_alerted = True
    try:
        import sys

        from django.core.mail import send_mail

        if subscription:
            from office.jobmail import subscription_mail
            subscription_mail(sys.argv[1:], rec)
            return
        if not fallback_enabled:
            # 구독만 쓰는 운영: 멈춘 작업·한도 해제 시각·[한도 풀리면 다시 실행] 버튼(office.jobmail)
            try:
                from office.jobmail import limit_mail
                if limit_mail(sys.argv[1:], rec.get('fallback', ''), rec.get('model', '')):
                    return
            except Exception:  # noqa: BLE001 — 버튼 메일이 안 되면 아래 기본 메일로
                logger.exception('한도 중단 메일(버튼) 실패 — 기본 메일로 보냅니다')
        recipients = [email for _name, email in getattr(settings, 'ADMINS', []) if email]
        if not recipients:
            return
        job = ' '.join([os.path.basename(sys.argv[0])] + sys.argv[1:4]) if sys.argv else '?'
        what = 'API 로 폴백해 처리했습니다(과금 발생).' if fallback_enabled else 'API 폴백이 꺼져 있어 작업이 실패했습니다.'
        body = '\n'.join([
            f'Claude Code 구독(CLI) 호출이 실패해 {what}',
            '',
            f'작업: {job}',
            f'모델: {rec["model"]}',
            f'사유: {rec["fallback"]}',
            '',
            '흔한 원인:',
            '- 사용량 한도(5시간/주간) 소진 → 한도가 풀리면 다음 호출부터 자동으로 구독 경로로 돌아옵니다.',
            '- 토큰 만료·취소 → 로컬에서 `claude setup-token` 재발급 후 서버 .env 의 CLAUDE_CODE_OAUTH_TOKEN 교체.',
            '- CLI 미설치·경로 변경 → 서버 .env 의 CLAUDE_CLI_BIN 확인.',
            '',
            '같은 작업 안의 이후 폴백은 메일을 생략합니다. 전체 내역: grep "claude backend=" logs/*.log',
        ])
        subject = '[TechChang] Claude 구독 호출 실패 → ' + ('API 폴백 발생' if fallback_enabled else '작업 실패')
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=True)
    except Exception:  # noqa: BLE001 — 알림 실패가 본 작업을 막으면 안 된다
        logger.exception('폴백 알림 메일 발송 실패')


# ───────────────────────────── Claude Code CLI(구독) 백엔드
BACKEND_ENV = 'CLAUDE_BACKEND'        # 'api'(기본) | 'cli'
FALLBACK_ENV = 'CLAUDE_CLI_FALLBACK'  # 'false' 면 CLI 실패 시 API 로 넘기지 않고 예외
CLI_BIN_ENV = 'CLAUDE_CLI_BIN'        # cron 의 PATH 에 claude 가 없을 때 절대 경로
CLI_TIMEOUT = int(os.environ.get('CLAUDE_CLI_TIMEOUT', '1200'))
# 인자 하나의 길이 상한(Linux MAX_ARG_STRLEN 128KB) 아래로 여유를 둔다
_SYSTEM_ARG_LIMIT = 100_000
# 에이전트에게 열어 줄 수 있는 도구는 읽기 전용 웹 도구뿐이다 — 파일 수정·셸 실행은 열지 않는다
CLI_SAFE_TOOLS = ('WebSearch', 'WebFetch')
# WebFetch 는 서버에서 직접 접속하고 사설 주소를 막지 않는다(2026-11-24 운영 확인: 127.0.0.1 로 TLS 접속 도달).
# 지금은 http→https 자동 전환 덕에 평문 HTTP 인 메타데이터(IMDSv1)·내부 포트를 못 읽지만, 그건 CLI 동작이라
# 내부 주소를 거부 규칙으로도 막는다(운영 확인: 거부 규칙이면 접속 자체가 없음).
# shortcut: 호스트 이름 규칙이라 내부 IP 로 풀리는 외부 도메인은 못 막는다 — 근본 대책은 OCI IMDSv1 끄기.
CLI_DENY_FETCH_HOSTS = ('localhost', '127.0.0.1', '0.0.0.0', '169.254.169.254', '169.254.0.2',
                        'metadata.google.internal', 'metadata')


class CliUnavailable(ProviderUnavailable):
    """Claude CLI 실패. 사용량 한도 오류만 Codex 구독으로 넘긴다."""
    def __init__(self, reason, **kwargs):
        super().__init__(reason, provider='claude', **kwargs)


def _cli_ask(prompt: str, *, system: str, model: ClaudeModel | str,
             timeout: int | None = None, tools: tuple = (), effort: str | None = None) -> tuple[str, dict]:
    """
    `claude -p` 로 1회 호출. Claude Code 기본 시스템 프롬프트·도구·설정·MCP 를 모두 끄고
    빈 임시 디렉터리에서 돌려, API 호출과 같은 '시스템+사용자 메시지 1턴'만 남긴다.
    tools 를 주면 그 도구만 켜고 허용한다(웹 검색·열람). 파일·셸 도구는 어떤 경우에도 켜지 않는다.
    인증은 CLAUDE_CODE_OAUTH_TOKEN(`claude setup-token`) 또는 로그인 세션.
    """
    binary = os.environ.get(CLI_BIN_ENV) or shutil.which('claude')
    if not binary:
        raise CliUnavailable('claude 실행 파일을 찾을 수 없음')

    if len(system.encode('utf-8')) > _SYSTEM_ARG_LIMIT:
        prompt = f'{system}\n\n---\n\n{prompt}'
        system = ''

    cmd = [
        binary, '-p', '--output-format', 'json', '--model', str(model),
        '--tools', ','.join(t for t in tools if t in CLI_SAFE_TOOLS),
        '--setting-sources', '', '--strict-mcp-config',
        '--disable-slash-commands', '--no-session-persistence',
    ]
    allowed = [t for t in tools if t in CLI_SAFE_TOOLS]
    if allowed:
        cmd += ['--allowedTools', *allowed]
    if 'WebFetch' in allowed:
        cmd += ['--disallowedTools', *(f'WebFetch(domain:{h})' for h in CLI_DENY_FETCH_HOSTS)]
    if effort:
        cmd += ['--effort', effort]
    if system:
        cmd += ['--system-prompt', system]

    from office.environment import claude_environment
    env = claude_environment()
    # API 키가 보이면 CLI 가 구독 대신 API 키로 과금한다 → 반드시 지운다
    env.pop('ANTHROPIC_API_KEY', None)
    env.pop(BACKEND_ENV, None)

    with tempfile.TemporaryDirectory(prefix='claude-cli-') as cwd:
        try:
            proc = subprocess.run(
                cmd, input=prompt, capture_output=True, text=True, encoding='utf-8',
                cwd=cwd, env=env, timeout=timeout or CLI_TIMEOUT,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CliUnavailable(f'실행 오류: {exc}') from exc

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise CliUnavailable(f'exit={proc.returncode} 출력 해석 불가: {(proc.stderr or proc.stdout)[:300]}')

    if not isinstance(data, dict):
        raise CliUnavailable('Claude CLI 응답이 객체가 아니에요.', kind='protocol')
    out = (data.get('result') or '').strip()
    if proc.returncode != 0 or data.get('is_error') or data.get('subtype') != 'success' or not out:
        detail = out or json.dumps(data.get('errors') or data.get('error') or data.get('message')
                                   or proc.stderr or '최종 응답이 없어요.', ensure_ascii=False)
        raise CliUnavailable(f"exit={proc.returncode} subtype={data.get('subtype')} {detail[:1500]}")

    usage = data.get('usage') or {}
    tools_used = usage.get('server_tool_use') if isinstance(usage.get('server_tool_use'), dict) else {}
    return out, {'input_tokens': usage.get('input_tokens'), 'output_tokens': usage.get('output_tokens'),
                 'cache_read_input_tokens': usage.get('cache_read_input_tokens'),
                 'cache_creation_input_tokens': usage.get('cache_creation_input_tokens'),
                 # 도구를 몇 번 돌았나 — 팩트체크 토큰이 불어난 이유를 가리려고 남겨요(관리 화면 토큰 탭)
                 'num_turns': data.get('num_turns'),
                 'web_search_requests': tools_used.get('web_search_requests'),
                 'web_fetch_requests': tools_used.get('web_fetch_requests')}


def ask_stream(
    prompt: str,
    *,
    system: str = '',
    model: ClaudeModel | str = DEFAULT_MODEL,
    max_tokens: int = 2048,
) -> Generator[str, None, None]:
    """
    Claude 응답을 스트리밍으로 반환하는 제너레이터입니다.

    사용 예시 (Django view):
        from django.http import StreamingHttpResponse
        from common.services.claude import ask_stream

        def my_view(request):
            return StreamingHttpResponse(
                ask_stream("긴 글을 써줘"),
                content_type='text/plain; charset=utf-8',
            )
    """
    if subscriptions.enabled() or os.environ.get(BACKEND_ENV, 'api').lower() == 'cli':
        # CLI는 최종 응답을 검증한 다음 한 덩어리로 전달한다.
        yield ask(prompt, system=system, model=model, max_tokens=max_tokens)
        return
    client = _get_client()

    kwargs = dict(
        model=str(model),
        max_tokens=max_tokens,
        messages=[{'role': 'user', 'content': prompt}],
    )
    if system:
        kwargs['system'] = system

    with client.messages.stream(**kwargs) as stream:
        for text in stream.text_stream:
            yield text


def ask_json(
    prompt: str,
    *,
    system: str = '',
    model: ClaudeModel | str = DEFAULT_MODEL,
    max_tokens: int = 2048,
    output_schema: dict | None = None,
    allow_codex: bool = True,
) -> dict:
    """
    JSON 응답을 기대하는 요청에 사용합니다.
    Claude가 ```json ... ``` 블록으로 응답하면 자동으로 파싱합니다.

    Raises:
        ValueError: JSON 파싱 실패 시
    """
    import json
    import re

    extra = {'output_schema': output_schema} if output_schema is not None else {}
    if not allow_codex:
        extra['allow_codex'] = False
    raw = ask(prompt, system=system, model=model, max_tokens=max_tokens, **extra)

    # ```json ... ``` 블록 추출
    match = re.search(r'```(?:json)?\s*([\s\S]+?)```', raw)
    json_str = match.group(1).strip() if match else raw.strip()

    try:
        return json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise ValueError(f'Claude 응답을 JSON으로 파싱할 수 없습니다: {exc}\n원본: {raw[:200]}')
