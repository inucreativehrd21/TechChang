const TAU = 2 * Math.PI;
const between = (min, max) => min + Math.random() * (max - min);
const randomIndex = length => Math.floor(Math.random() * length);

export function createAmbience(context, sheet, sprites, layout, actors) {
  const periods = actors.map((_, i) => 2400 + i * 140);
  const candlePeriods = [440, 620, 520, 710, 570];
  const starPeriods = layout.stars.map(() => between(3000, 9000));
  const intervals = {book: [20000, 45000], candle: [20000, 45000], owl: [25000, 40000]};
  const durations = {book: [4000, 6000], candle: [1000, 2000], owl: [650, 1100]};
  const next = {book: between(20000, 23000), candle: between(28000, 45000), owl: between(25000, 40000)};
  const events = Object.keys(next);
  let event = null;

  function draw(tag, frame, x, y) {
    const {x: sx, y: sy, w, h} = sprites[tag][frame];
    context.drawImage(sheet, sx, sy, w, h, x, y, w, h);
  }
  function beginEvent(time, idle) {
    if (event && (!idle || time >= event.end)) {
      next[event.type] = time + between(...intervals[event.type]);
      event = null;
    }
    if (!idle) {
      for (const type of events) {
        if (next[type] <= time) next[type] = time + between(...intervals[type]);
      }
      return null;
    }
    if (!event) {
      const type = events.reduce((first, type) => next[type] < next[first] ? type : first);
      if (time >= next[type]) {
        const duration = between(...durations[type]);
        const index = type === 'book' ? randomIndex(layout.books.length) : randomIndex(layout.candles.length);
        event = {type, index, start: time, end: time + duration, duration};
      }
    }
    return event;
  }
  function drawBook(book, i, event, time) {
    if (event?.type !== 'book' || event.index !== i) {
      draw(`book-${i}`, 0, book.x, book.y);
      return;
    }
    const phase = (time - event.start) / event.duration;
    const travel = Math.min(1, phase * 4, (1 - phase) * 4);
    draw(`gap-${i}`, 0, book.x, book.y);
    const {w, h} = sprites[`book-${i}`][0];
    const x = book.x + (w - 15) / 2 + (book.toX - book.x) * travel;
    const y = book.y + (h - 25) / 2 + (book.toY - book.y) * travel
      + Math.sin(phase * TAU * 2) * travel;
    draw(`book-${i}`, phase < .28 ? 1 : phase < .72 ? 2 : 3, Math.round(x), Math.round(y));
  }
  return {
    paint(time, {animate, quiet, subdued}) {
      const movement = animate ? time : 0;
      const incident = animate ? beginEvent(time, quiet) : null;
      layout.books.forEach((book, i) => drawBook(book, i, incident, movement));
      const {x, y} = layout.moon;
      const moonLift = Math.round((1 - Math.cos(movement * TAU / 7400)) / 2);
      draw('halo', subdued ? 0 : Math.floor(movement / 3700) % 2, x, y - moonLift);
      draw('moon', 0, x, y - moonLift);
      layout.stars.forEach(({x, y}, i) => {
        const phase = (movement + i * 140) % starPeriods[i];
        draw('star', movement > 0 && phase < 620 ? (subdued ? 1 : 2) : 0, x, y);
      });
      layout.sigil.forEach(({x, y}, i) => {
        const phase = movement % 10000 - i * 450;
        draw('sigil', movement > 0 && phase > 50 && phase < 450 && !subdued ? 2 : 0, x, y);
      });
      const ring = layout.ring;
      draw('ring', subdued ? 0 : Math.floor(movement / 1200) % 3, ring.x, ring.y);
      layout.candles.forEach(({x, y, glowY}, i) => {
        if (incident?.type === 'candle' && incident.index === i) {
          const phase = (movement - incident.start) / incident.duration;
          draw('candle-out', 0, x - 5, y - 11);
          if (phase < .85) draw('smoke', Math.floor(phase * 4), x - 6, y - 18);
        } else {
          const phase = Math.floor((movement + i * 85) / candlePeriods[i]);
          const flicker = [0, 2, 1, 0, 3, 1, 2][phase % 7];
          draw('candle-glow', subdued ? 0 : flicker, x - 14, glowY - 1);
          draw('candle-flicker', subdued && flicker === 2 ? 0 : flicker, x - 5, y - 11);
        }
      });
      return incident;
    },
    shadow(x, y) { draw('shadow', 0, x + 6, y + 48); },
    lift(i, time, subdued) {
      const phase = Math.max(0, time - 130 * i);
      const height = subdued ? 1 : 1 + i % 2;
      return Math.round(height * (1 - Math.cos(phase * TAU / periods[i])) / 2);
    },
    owl(incident, time, x, y) {
      if (incident?.type !== 'owl') return false;
      const phase = (time - incident.start) / incident.duration;
      draw('owl-' + (phase < .18 || phase > .84 ? 'blink' : 'turn'), 0, x, y);
      return true;
    },
  };
}

const PAD = 2;
const PHASES = 4;
const INNER = [165, 180, 252];
const OUTER = [99, 102, 241];

function touches(mask, i, stride) {
  return mask[i - 1] || mask[i + 1] || mask[i - stride] || mask[i + stride];
}

function buildAura(sheet, pose, width, height) {
  const surface = document.createElement('canvas');
  surface.width = width + 2 * PAD;
  surface.height = height + 2 * PAD;
  const context = surface.getContext('2d', {willReadFrequently: true});
  context.drawImage(sheet, width * pose, 0, width, height, PAD, PAD, width, height);
  const {width: stride, height: rows} = surface;
  const image = context.getImageData(0, 0, stride, rows);
  const filled = new Uint8Array(stride * rows);
  const inner = new Uint8Array(filled.length);
  for (let i = 0; i < filled.length; i++) filled[i] = Number(image.data[i * 4 + 3] > 0);
  for (let y = 1; y < rows - 1; y++) {
    for (let x = 1; x < stride - 1; x++) {
      const i = y * stride + x;
      inner[i] = Number(!filled[i] && touches(filled, i, stride));
    }
  }
  const rings = [[], []];
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < stride; x++) {
      const i = y * stride + x;
      if (filled[i]) continue;
      if (inner[i]) rings[0].push({x, y});
      else if ((x > 0 && inner[i - 1]) || (x < stride - 1 && inner[i + 1])
          || inner[i - stride] || inner[i + stride]) rings[1].push({x, y});
    }
  }
  const samples = rings[0].filter(({y}) => y >= 5 && y <= 28);
  const anchors = [samples.find(({x}) => x < stride / 2),
    samples.findLast(({x}) => x > stride / 2)].filter(Boolean);
  const layers = rings.map((pixels, layer) => Array.from({length: PHASES + 1}, (_, phase) => {
    const buffer = document.createElement('canvas');
    buffer.width = stride;
    buffer.height = rows;
    const ctx = buffer.getContext('2d');
    const data = ctx.createImageData(stride, rows);
    const rgb = layer ? OUTER : INNER;
    for (const {x, y} of pixels) {
      const lit = phase === PHASES || (x + y + phase) % PHASES < 2;
      const alpha = layer ? (lit ? 112 : 52) : (lit ? 248 : 126);
      const offset = (y * stride + x) * 4;
      data.data[offset] = rgb[0];
      data.data[offset + 1] = rgb[1];
      data.data[offset + 2] = rgb[2];
      data.data[offset + 3] = alpha;
    }
    ctx.putImageData(data, 0, 0);
    return buffer;
  }));
  return {layers, anchors};
}

export function createAuras(context) {
  const cache = new Map();
  return {
    draw(agent, sheet, pose, x, y, width, height, elapsed, animate) {
      const key = `${agent}/${pose}`;
      if (!cache.has(key)) cache.set(key, buildAura(sheet, pose, width, height));
      const {layers, anchors} = cache.get(key);
      const phase = animate ? Math.floor(elapsed / 125) % PHASES : PHASES;
      context.drawImage(layers[1][phase], x - PAD, y - PAD);
      context.drawImage(sheet, width * pose, 0, width, height, x, y, width, height);
      context.drawImage(layers[0][phase], x - PAD, y - PAD);
      if (!animate) return;
      anchors.forEach((anchor, i) => {
        const age = (elapsed + i * 310) % 1820;
        if (age >= 500) return;
        const rise = Math.min(4, 1 + Math.floor(age / 125));
        context.fillStyle = rise > 2 ? '#6366f1' : '#a5b4fc';
        context.fillRect(x + anchor.x - PAD, y + anchor.y - PAD - rise, rise < 2 ? 2 : 1, 1);
      });
    },
  };
}
