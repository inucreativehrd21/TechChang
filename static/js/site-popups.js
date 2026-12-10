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
}());
