(() => {
    const { visitDay, visitUrl } = document.currentScript.dataset;
    const csrfToken = window.CSRF_TOKEN;
    if (!csrfToken || csrfToken === 'NOTPROVIDED') {
        return;
    }

    function reportVisibleVisit() {
        if (document.visibilityState !== 'visible' || document.prerendering) {
            return;
        }
        document.removeEventListener('visibilitychange', reportVisibleVisit);
        document.removeEventListener('prerenderingchange', reportVisibleVisit);
        fetch(visitUrl, {
            method: 'POST',
            mode: 'same-origin',
            credentials: 'same-origin',
            keepalive: true,
            headers: { 'X-CSRFToken': csrfToken, 'X-Visit-Day': visitDay },
        }).catch(() => {
            // 방문 신호를 전송하지 못해도 페이지 사용에는 영향이 없어요.
        });
    }

    document.addEventListener('visibilitychange', reportVisibleVisit);
    if (document.prerendering) {
        document.addEventListener('prerenderingchange', reportVisibleVisit);
    }
    reportVisibleVisit();
})();
