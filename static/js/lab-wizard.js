/* The poster stays under the optional animation and keyboard-accessible names. */
export async function createLabScene({canvas, labels, roster, onSelect, reducedMotion, onFailure}) {
  const viewport = canvas.parentElement;
  const root = canvas.closest('[data-engine]');
  const layoutURL = new URL(root.dataset.layoutUrl, location.href);
  const abort = new AbortController();
  const {signal} = abort;
  const listen = (element, event, handler) => element.addEventListener(event, handler, {signal});
  const asset = path => new URL(path + layoutURL.search, layoutURL).href;
  async function readJSON(url) {
    const response = await fetch(url, {signal});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  }
  async function image(path) {
    const img = new Image();
    img.src = asset(path);
    await img.decode();
    return img;
  }

  const layout = await readJSON(layoutURL);
  const {width, height, pixelScale} = layout;
  const actors = Object.entries(layout.people).sort((a, b) => a[1].layer - b[1].layer);
  const context = canvas.getContext('2d');
  if (!context) throw new Error('Canvas 2D is unavailable.');
  canvas.width = width / pixelScale;
  canvas.height = height / pixelScale;
  context.imageSmoothingEnabled = false;

  const poster = document.getElementById('lab-poster').cloneNode();
  poster.removeAttribute('id');
  poster.className = 'tc-lp-background tc-lw-pixel';
  poster.draggable = false;
  await poster.decode();

  const frame = document.createElement('div');
  frame.className = 'tc-lp-frame tc-lw-wizard';
  frame.tabIndex = 0;
  frame.setAttribute('role', 'group');
  frame.setAttribute('aria-label', '마법사 연구실');
  frame.setAttribute('aria-describedby', 'lab-scene-help');
  const plane = document.createElement('div');
  plane.className = 'tc-lp-plane';
  plane.style.aspectRatio = `${width} / ${height}`;
  const buttons = new Map();
  let selected = '', active = '', meeting = '', replayCamera;
  let scale = 1, x = 0, y = 0, drag, moved = false;
  const clamp = (n, min, max) => Math.max(min, Math.min(max, n));
  function transform() {
    const limit = 50 * (scale - 1);
    x = clamp(x, -limit, limit);
    y = clamp(y, -limit, limit);
    plane.style.transform = `translate(${x}%, ${y}%) scale(${scale})`;
    frame.dataset.zoomed = String(scale > 1);
  }
  function center(key) {
    const p = layout.people[key];
    if (!p || scale === 1) return;
    x = (50 - (p.x + p.width / 2) / width * 100) * scale;
    y = (50 - (p.y + p.height / 2) / height * 100) * scale;
    transform();
  }
  function zoom(factor) { scale = clamp(scale / factor, 1, 2.2); center(meeting || selected); transform(); }
  function reset() { scale = 1; x = 0; y = 0; transform(); }
  function markPeople() {
    for (const [key, button] of buttons) {
      button.setAttribute('aria-pressed', String(key === selected));
      button.classList.toggle('is-selected', key === selected);
      button.classList.toggle('is-active', key === active);
      button.classList.toggle('is-speaking', key === meeting);
    }
  }
  for (const agent of roster) {
    const p = layout.people[agent.key];
    if (!p) continue;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'tc-lp-person tc-lp-person--integrated';
    button.dataset.person = agent.key;
    button.setAttribute('aria-label', `${agent.name} · ${agent.title}`);
    button.setAttribute('aria-controls', 'lab-person-detail');
    Object.assign(button.style, {
      left: `${p.x / width * 100}%`, top: `${p.y / height * 100}%`,
      width: `${p.width / width * 100}%`, height: `${p.height / height * 100}%`, zIndex: p.layer,
    });
    const name = document.createElement('span');
    name.className = 'tc-lp-name';
    name.setAttribute('aria-hidden', 'true');
    name.textContent = agent.name;
    button.append(name);
    listen(button, 'click', event => { if (!moved || event.detail === 0) onSelect(agent.key); });
    listen(button, 'focus', () => center(agent.key));
    buttons.set(agent.key, button);
  }
  markPeople();
  labels.replaceChildren(...buttons.values());
  labels.removeAttribute('aria-hidden');
  canvas.tabIndex = -1;
  canvas.setAttribute('aria-hidden', 'true');
  plane.append(poster, canvas, labels);
  frame.append(plane);
  viewport.append(frame);

  listen(frame, 'pointerdown', e => {
    moved = false;
    if (scale <= 1 || e.button !== 0) return;
    drag = {id: e.pointerId, px: e.clientX, py: e.clientY, x, y};
  });
  listen(frame, 'pointermove', e => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.px, dy = e.clientY - drag.py;
    if (!moved && Math.abs(dx) + Math.abs(dy) < 6) return;
    if (!moved) frame.setPointerCapture(e.pointerId);
    moved = true;
    frame.dataset.dragging = 'true';
    x = drag.x + dx / plane.clientWidth * 100;
    y = drag.y + dy / plane.clientHeight * 100;
    transform();
  });
  const endDrag = () => { drag = null; frame.dataset.dragging = 'false'; };
  for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) listen(frame, event, endDrag);
  listen(frame, 'keydown', e => {
    if (e.key === '+' || e.key === '=') zoom(.88);
    else if (e.key === '-') zoom(1.14);
    else if (e.key === 'Escape') { onSelect(''); reset(); }
    else if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)) {
      if (scale === 1) scale = 1.35;
      x += e.key === 'ArrowLeft' ? 6 : e.key === 'ArrowRight' ? -6 : 0;
      y += e.key === 'ArrowUp' ? 6 : e.key === 'ArrowDown' ? -6 : 0;
      transform();
    } else return;
    e.preventDefault();
  });

  const motionPreference = matchMedia('(prefers-reduced-motion: reduce)');
  let paused = reducedMotion, visible = true, inView = false;
  let timer, sequence = 0, live = {}, cue = '', key = '', index = 0, lintFrame = -1;
  let roomAssets;
  const effects = new Map();
  function loadRoom() {
    roomAssets ??= Promise.all([
      image('room.png'), image('props.png'),
      Promise.all(actors.map(async ([agent]) => [agent, await image(`people/${agent}.png`)])),
    ]).then(([room, props, people]) => ({room, props, people: new Map(people)}));
    return roomAssets;
  }
  function loadEffect(step) {
    if (!effects.has(step)) {
      effects.set(step, Promise.all([readJSON(asset(`fx/${step}.json`)), image(`fx/${step}.png`)])
        .then(([data, sheet]) => ({frames: data.frames, loop: data.meta.pixelfx.loop, sheet})));
    }
    return effects.get(step);
  }
  const px = value => Math.round(value / pixelScale);
  function clear() {
    context.clearRect(0, 0, canvas.width, canvas.height);
    delete frame.dataset.effect;
  }
  function paintRoom(assets, working, number, paper, owlWorking = false) {
    context.drawImage(assets.room, 0, 0);
    for (const [agent, box] of actors) {
      const w = px(box.width), h = px(box.height);
      const pose = agent === working && Math.floor(number / 4) % 2 === 0 ? w : 0;
      context.drawImage(assets.people.get(agent), pose, 0, w, h, px(box.x), px(box.y), w, h);
    }
    const owlY = px(layout.owl.y), paperY = px(layout.paper.y);
    if (paper) context.drawImage(assets.props, 0, 0, 42, 28, px(layout.paper.x), paperY, 42, 28);
    context.drawImage(assets.props, owlWorking ? 64 : 42, 0, 22, 20,
      px(layout.owl.x), owlWorking ? paperY + 29 - Math.round(18 * Math.sin(number * Math.PI / 6)) : owlY, 22, 20);
  }
  function paintLint(assets) {
    frame.dataset.effect = 'lint';
    paintRoom(assets, '', lintFrame, true, true);
    context.fillStyle = '#6366f1';
    context.fillRect(px(layout.paper.x) + 13, px(layout.paper.y) + 9 + lintFrame * 2, 16, 1);
  }
  function paintEffect(assets, effect) {
    frame.dataset.effect = cue;
    paintRoom(assets, live.agent, index, !['refine', 'publish'].includes(cue));
    const box = layout.fx[cue];
    const {x, y, w, h} = effect.frames[index].frame;
    context.drawImage(effect.sheet, x, y, w, h, px(box.x), px(box.y), px(box.width), px(box.height));
  }
  function schedule(fn, delay) { timer = setTimeout(fn, delay); }
  function idle() {
    clear();
    if (live.state !== 'idle') return;
    // A quiet glint in the window, entirely on top of the poster.
    schedule(() => {
      context.fillStyle = '#e1e6ff';
      context.fillRect(328, 79, 1, 5);
      context.fillRect(326, 81, 5, 1);
      schedule(idle, 240);
    }, 4600);
  }
  async function play(current) {
    const [assets, effect] = await Promise.all([loadRoom(), loadEffect(cue)]);
    if (current !== sequence) return;
    if (lintFrame >= 0) {
      paintLint(assets);
      lintFrame = lintFrame < 5 ? lintFrame + 1 : -1;
      schedule(() => tick(current), 100);
      return;
    }
    if (index >= effect.frames.length) {
      if (effect.loop && live.state === 'running') index = 0;
      else { clear(); return; }
    }
    paintEffect(assets, effect);
    const delay = effect.frames[index].duration;
    index++;
    schedule(() => tick(current), delay);
  }
  function tick(current) {
    play(current).catch(() => { if (current === sequence && !signal.aborted) onFailure?.(); });
  }
  function updateMotion() {
    clearTimeout(timer);
    sequence++;
    const stopped = paused || motionPreference.matches || !visible || !inView;
    frame.dataset.paused = String(stopped);
    if (stopped) { clear(); return; }
    if (cue) tick(sequence);
    else idle();
  }
  const observer = new IntersectionObserver(([entry]) => {
    inView = entry.isIntersecting;
    updateMotion();
  });
  observer.observe(viewport);
  listen(motionPreference, 'change', updateMotion);

  return {
    select(agent) { selected = buttons.has(agent) ? agent : ''; markPeople(); center(selected); },
    setActive(agent) { active = buttons.has(agent) ? agent : ''; markPeople(); },
    setMeeting(agent) { meeting = buttons.has(agent) ? agent : ''; markPeople(); },
    setReplay(turn) {
      if (turn && !paused && !motionPreference.matches) {
        replayCamera ??= {scale, x, y};
        scale = Math.max(1.16, scale);
        center(meeting);
      } else if (!turn && replayCamera) {
        ({scale, x, y} = replayCamera);
        replayCamera = null;
        transform();
      }
    },
    setLive(data) {
      const step = data.step;
      const playable = Object.hasOwn(layout.fx, step) &&
        (data.state === 'running' || (step === 'publish' && data.state === 'done'));
      const next = playable ? step : '';
      const nextKey = JSON.stringify([next, data.agent, data.state, data.since, data.job_started]);
      const fromDraft = data.state === 'running' && next === 'check' && cue === 'draft' &&
        data.job_started === live.job_started;
      live = data;
      if (key === nextKey) return;
      key = nextKey;
      cue = next;
      index = 0;
      lintFrame = fromDraft && !paused && !motionPreference.matches && inView && visible ? 0 : -1;
      clear();
      updateMotion();
    },
    setVisible(value) { if (visible !== value) { visible = value; updateMotion(); } },
    setPaused(value) { if (paused !== value) { paused = value; updateMotion(); } },
    zoom, reset,
    dispose() {
      abort.abort();
      observer.disconnect();
      clearTimeout(timer);
      sequence++;
      clear();
      labels.replaceChildren();
      labels.setAttribute('aria-hidden', 'true');
      viewport.insertBefore(canvas, frame);
      viewport.insertBefore(labels, frame);
      frame.remove();
    },
  };
}
