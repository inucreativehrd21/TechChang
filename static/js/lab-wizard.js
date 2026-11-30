/* The poster stays under the optional animation and keyboard-accessible names. */
export async function createLabScene({canvas, labels, roster, onSelect, reducedMotion, onFailure, onPublishFinished}) {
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

  const ambientModule = new URL('./lab-wizard-ambient.js', import.meta.url);
  ambientModule.search = layoutURL.search;
  const [layout, {createAmbience, createAuras}] = await Promise.all([
    readJSON(layoutURL), import(ambientModule.href),
  ]);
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
  const FRAME_MS = 125;
  let paused = reducedMotion, visible = true, inView = false;
  let timer, sequence = 0, live = {}, cue = '', key = '', cueStarted, lint = false, effectFinished = false;
  let pendingReadyCount = 0, readyCount = 0, readyStarted = 0, readyAssets, readyArt;
  let roomAssets, clock = 0, clockAt = null, lastFrameAt = -Infinity, scenePainted = false;
  const effects = new Map();
  const auras = createAuras(context);
  const sceneTime = now => clock + (clockAt === null ? 0 : now - clockAt);
  const px = value => Math.round(value / pixelScale);

  function loadRoom() {
    roomAssets ??= Promise.all([
      image('room-base.png'), image('props.png'), loadSheet('ambient'),
      Promise.all(actors.map(async ([agent]) => [agent, await image(`people/${agent}.png`)])),
    ]).then(([room, props, ambient, people]) => ({
      room, props, people: new Map(people),
      ambience: createAmbience(context, ambient.sheet, ambient.data.frames, layout.ambient, actors),
    }));
    return roomAssets;
  }
  async function loadSheet(path) {
    const [data, sheet] = await Promise.all([readJSON(asset(`${path}.json`)), image(`${path}.png`)]);
    return {data, sheet};
  }
  function loadEffect(step) {
    if (!effects.has(step)) {
      const entry = {};
      effects.set(step, entry);
      loadSheet(`fx/${step}`).then(({data, sheet}) => {
        entry.art = {
          frames: data.frames, loop: data.meta.pixelfx.loop, sheet,
          duration: data.frames.reduce((total, sprite) => total + sprite.duration, 0),
        };
      }).catch(error => {
        entry.error = error;
      });
    }
    return effects.get(step);
  }
  function loadReady() {
    readyAssets ??= loadSheet('scroll-float').then(({data, sheet}) => {
      const tags = Object.fromEntries(data.meta.frameTags.map(({name, from, to}) => {
        const frames = data.frames.slice(from, to + 1);
        return [name, {frames, duration: frames.reduce((total, frame) => total + frame.duration, 0)}];
      }));
      if (signal.aborted || !tags.single?.duration || !tags.stack?.duration) return;
      readyArt = {sheet, tags};
      updateMotion();
    }).catch(() => {
      // The optional sprite can fail independently of the room and stage effects.
    });
  }
  function markFrame(name, value) {
    if (value && frame.dataset[name] !== value) frame.dataset[name] = value;
    else if (!value && frame.dataset[name]) delete frame.dataset[name];
  }
  function clear() {
    if (!scenePainted) return;
    context.clearRect(0, 0, canvas.width, canvas.height);
    scenePainted = false;
    for (const name of ['effect', 'readyCount', 'aura', 'ambientEvent']) markFrame(name, '');
  }
  function applyReady(animate, time) {
    if (cue === 'publish' && !effectFinished && animate && pendingReadyCount < readyCount) return;
    if (!readyCount && pendingReadyCount) readyStarted = time;
    readyCount = pendingReadyCount;
  }
  function spriteAt(frames, elapsed) {
    for (const sprite of frames) {
      if (elapsed < sprite.duration) return sprite;
      elapsed -= sprite.duration;
    }
  }
  function stageAt(time, animate) {
    if (!animate || !cue || effectFinished) return null;
    const entry = loadEffect(cue);
    if (entry.error) throw entry.error;
    const art = entry.art;
    if (!art) return null;
    cueStarted ??= time;
    const lintDuration = lint ? 600 : 0;
    const elapsed = time - cueStarted;
    if (elapsed < lintDuration) return {key: 'lint', number: Math.floor(elapsed / 100)};
    const phase = elapsed - lintDuration;
    const looping = art.loop && live.state === 'running';
    if (!looping && phase >= art.duration) {
      effectFinished = true;
      applyReady(animate, time);
      if (cue === 'publish') onPublishFinished?.();
      return null;
    }
    return {key: cue, sheet: art.sheet, sprite: spriteAt(art.frames, phase % art.duration)};
  }
  function paintRoom(assets, {working, stage, time, animate, floating}) {
    const subdued = live.state === 'running' || Boolean(stage);
    const visualTime = animate ? time : 0;
    context.drawImage(assets.room, 0, 0);
    const event = assets.ambience.paint(visualTime, {animate, quiet: live.state === 'idle', subdued});
    markFrame('ambientEvent', event?.type);
    if (floating) {
      const {x} = layout.paperFloat;
      const shadowX = px(x) + 12;
      const shadowY = px(layout.paper.y) + 15;
      context.fillStyle = '#6366f133';
      context.fillRect(shadowX, shadowY, 22, 1);
      context.fillRect(shadowX - 3, shadowY + 1, 28, 2);
      context.fillRect(shadowX + 2, shadowY + 3, 18, 1);
    }
    for (const [, box] of actors) assets.ambience.shadow(px(box.x), px(box.y));
    for (const [i, [agent, box]] of actors.entries()) {
      const w = px(box.width), h = px(box.height), x = px(box.x);
      const y = px(box.y) - assets.ambience.lift(i, visualTime, subdued);
      const sheet = assets.people.get(agent);
      if (agent === working) {
        const elapsed = animate ? Math.max(0, time - (cueStarted ?? time)) : 0;
        const pose = animate ? Math.floor(elapsed / 400) % 2 : 0;
        auras.draw(agent, sheet, pose, x, y, w, h, elapsed, animate);
      } else context.drawImage(sheet, 0, 0, w, h, x, y, w, h);
    }
    const stageKey = stage?.key;
    const paper = stageKey !== 'refine' && stageKey !== 'publish'
      && (!floating || (working && stageKey !== 'meeting' && stageKey !== 'brief'));
    const owlY = px(layout.owl.y), paperY = px(layout.paper.y);
    if (paper) context.drawImage(assets.props, 0, 0, 42, 28, px(layout.paper.x), paperY, 42, 28);
    if (!assets.ambience.owl(event, visualTime, px(layout.owl.x), owlY)) {
      const owlWorking = stageKey === 'lint';
      context.drawImage(assets.props, owlWorking ? 64 : 42, 0, 22, 20,
        px(layout.owl.x), owlWorking ? paperY + 29 - Math.round(18 * Math.sin(stage.number * Math.PI / 6)) : owlY, 22, 20);
    }
  }
  function paintStage(stage) {
    if (stage.key === 'lint') {
      context.fillStyle = '#6366f1';
      context.fillRect(px(layout.paper.x) + 13, px(layout.paper.y) + 9 + stage.number * 2, 16, 1);
      return;
    }
    const box = layout.fx[stage.key];
    const {x, y, w, h} = stage.sprite.frame;
    context.drawImage(stage.sheet, x, y, w, h, px(box.x), px(box.y), px(box.width), px(box.height));
  }
  function paintReady(time, animate) {
    const {frames, duration} = readyArt.tags[readyCount > 1 ? 'stack' : 'single'];
    const elapsed = animate ? Math.max(0, time - readyStarted) % duration : 0;
    const {x, y, w, h} = spriteAt(frames, elapsed).frame;
    context.drawImage(readyArt.sheet, x, y, w, h, px(layout.paperFloat.x), px(layout.paperFloat.y), w, h);
  }
  async function play(current, animate, working) {
    const assets = await loadRoom();
    if (current !== sequence) return;
    const now = performance.now();
    const delay = FRAME_MS - (now - lastFrameAt);
    if (animate && delay > 0) {
      timer = setTimeout(() => tick(current, animate, working), delay);
      return;
    }
    lastFrameAt = now;
    if (animate) clockAt ??= now;
    const time = Math.floor(sceneTime(now) / FRAME_MS) * FRAME_MS;
    const stage = stageAt(time, animate);
    const floating = Boolean(readyCount && readyArt);
    paintRoom(assets, {working, stage, time, animate, floating});
    scenePainted = true;
    if (stage) paintStage(stage);
    if (floating) paintReady(time, animate);
    markFrame('effect', stage?.key);
    markFrame('aura', working);
    markFrame('readyCount', floating ? String(readyCount) : '');
    if (animate) timer = setTimeout(() => tick(current, animate, working), FRAME_MS);
  }
  function tick(current, animate, working) {
    play(current, animate, working).catch(() => { if (current === sequence && !signal.aborted) onFailure?.(); });
  }
  function updateMotion() {
    clearTimeout(timer);
    sequence++;
    const animate = !paused && !motionPreference.matches;
    const onScreen = visible && inView;
    const now = performance.now();
    if ((!animate || !onScreen) && clockAt !== null) {
      clock = sceneTime(now);
      clockAt = null;
    }
    frame.dataset.paused = String(!animate || !onScreen);
    applyReady(animate, sceneTime(now));
    if (!onScreen) return;
    if (readyCount && layout.paperFloat) loadReady();
    const working = live.state === 'running' && buttons.has(live.agent) ? live.agent : '';
    if (animate || working || (readyCount && readyArt)) tick(sequence, animate, working);
    else clear();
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
      cueStarted = undefined;
      effectFinished = false;
      lint = fromDraft && !paused && !motionPreference.matches && inView && visible;
      updateMotion();
    },
    setReady(data) {
      const count = data?.count ?? 0;
      if (pendingReadyCount === count) return;
      pendingReadyCount = count;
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
