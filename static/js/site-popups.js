(function () {
    'use strict';
    // 안내 창은 한 화면에 하나만 띄워요. 다시 볼지 여부는 이 브라우저의 localStorage 에만 남겨요(서버로 보내지 않음).
    function load(key) { try { return window.localStorage.getItem(key); } catch (e) { return null; } }
    function save(key, value) { try { window.localStorage.setItem(key, value); } catch (e) { /* 저장 불가(사생활 모드)면 다음에 또 떠요 */ } }
    function open(dialog) {
        if (!dialog || typeof dialog.showModal !== 'function') return false;
        dialog.showModal();
        return true;
    }

    var notice = document.getElementById('privacy-notice');
    if (notice && load('tc_privacy_notice') !== notice.dataset.version) {
        var acknowledge = function () { save('tc_privacy_notice', notice.dataset.version); };
        notice.querySelector('[data-popup-close]').addEventListener('click', function () { notice.close(); });
        notice.querySelector('[data-popup-ack]').addEventListener('click', acknowledge);
        notice.addEventListener('close', acknowledge);
        if (open(notice)) return;
    }

    // 이용 의견 — 닫으면 14일, 보내면 60일 동안 다시 띄우지 않아요.
    var feedback = document.getElementById('site-feedback');
    if (!feedback || Date.now() < Number(load('tc_feedback_next') || 0)) return;
    var DAY = 864e5;
    var form = feedback.querySelector('[data-feedback-form]');
    var text = form.querySelector('textarea');
    var count = form.querySelector('[data-feedback-count]');
    var status = form.querySelector('[data-feedback-status]');
    var submit = form.querySelector('[type="submit"]');
    var sent = false;

    text.addEventListener('input', function () { count.textContent = text.value.length; });
    feedback.querySelector('[data-popup-close]').addEventListener('click', function () { feedback.close(); });
    feedback.addEventListener('close', function () {
        save('tc_feedback_next', String(Date.now() + (sent ? 60 : 14) * DAY));
    });
    form.addEventListener('submit', function (event) {
        event.preventDefault();
        submit.disabled = true;
        status.className = 'tc-popup-status';
        status.textContent = '보내는 중이에요…';
        fetch(form.action, {
            method: 'POST', body: new FormData(form), credentials: 'same-origin',
            headers: { Accept: 'application/json' },
        }).then(function (response) {
            return response.json().catch(function () { return {}; }).then(function (data) {
                if (!response.ok || !data.ok) throw new Error(data.error || '의견을 보내지 못했어요. 잠시 뒤 다시 시도해 주세요.');
            });
        }).then(function () {
            sent = true;
            status.className = 'tc-popup-status is-done';
            status.textContent = '의견을 보내 주셔서 고마워요. 꼼꼼히 읽어 볼게요.';
            text.disabled = true;
            window.setTimeout(function () { feedback.close(); }, 1600);
        }).catch(function (error) {
            // fetch 자체가 실패(TypeError)하면 브라우저 원문 대신 안내 문구를 보여 줘요.
            status.textContent = error instanceof TypeError ? '연결이 불안정해 보내지 못했어요. 잠시 뒤 다시 시도해 주세요.' : error.message;
            submit.disabled = false;
        });
    });
    open(feedback);
}());
