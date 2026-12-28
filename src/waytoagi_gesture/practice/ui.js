(() => {
  'use strict';
  const M = GestureModel;
  const byId = id => document.getElementById(id);
  const pad = byId('pad');
  const seek = byId('seek');
  const actions = name => [...document.querySelectorAll('[data-' + name + ']')];
  const sampleStep = 1000 / M.fps;
  const maxSamples = M.fps * 15 + 1;
  let settings = {...M.defaults};
  let route = 'loops';
  let custom = [];
  let points = M.samples(route);
  let frames;
  let index = points.length - 1;
  let speed = 1;
  let playing = false;
  let raf = 0;
  let drawing = null;
  let revision = 0;

  function message(text, error = false) {
    const label = byId('message');
    label.textContent = text;
    label.classList.toggle('error', error);
  }

  function coordinates(id, point) {
    byId(id).textContent = point ? point[0].toFixed(1) : '—';
    byId(id + 'Y').textContent = point ? point[1].toFixed(1) : '—';
  }

  const history = byId('history');
  const table = byId('historyRows');
  let activeFrame;

  function markFrame() {
    if (!history.open || drawing) return;
    activeFrame?.removeAttribute('aria-current');
    activeFrame = table.children[index];
    activeFrame?.setAttribute('aria-current', 'true');
  }

  function listFrames() {
    if (!history.open) return;
    byId('historyData').hidden = Boolean(drawing);
    if (drawing) return;
    const rows = frames.map((frame, i) => {
      const tr = document.createElement('tr');
      const label = document.createElement('th');
      label.scope = 'row';
      const jump = document.createElement('button');
      jump.textContent = String(i + 1);
      jump.setAttribute('aria-label', '定位第 ' + (i + 1) + ' 帧');
      jump.onclick = () => { pause(); index = i; draw(); };
      label.append(jump);
      tr.append(label);
      for (const pair of [frame.finger, frame.goal, frame.cursor]) {
        const td = document.createElement('td');
        td.textContent = pair ? pair.map(v => v.toFixed(1)).join(', ') : '—';
        tr.append(td);
      }
      return tr;
    });
    table.replaceChildren(...rows);
    markFrame();
  }
  history.ontoggle = listFrames;

  function draw() {
    markFrame();
    const row = frames[index];
    coordinates('finger', row.finger);
    coordinates('goal', row.goal);
    coordinates('cursor', row.cursor);
    coordinates('delta', row.goal && row.cursor ?
      row.goal.map((v, axis) => v - row.cursor[axis]) : null);
    byId('hint').textContent = drawing ? '采样中 · 上限 15 秒' :
      !row.goal ? '中心停留' : route === 'custom' ? '自定义轨迹' : '模拟轨迹';
    byId('frame').textContent = '第 ' + (index + 1) + ' 帧';
    seek.value = String(index);
    seek.setAttribute('aria-valuetext', '第 ' + (index + 1) + ' 帧，共 ' + frames.length + ' 帧');
    byId('time').textContent = (index / M.fps).toFixed(1) + ' / ' +
      ((frames.length - 1) / M.fps).toFixed(1) + ' 秒';
  }

  function render() {
    frames = M.replay(points, settings);
    seek.max = String(frames.length - 1);
    index = Math.min(index, frames.length - 1);
    for (const button of actions('route')) {
      button.hidden = button.dataset.route === 'custom' && !custom.length;
      button.setAttribute('aria-pressed', String(button.dataset.route === route));
    }
    for (const button of actions('k')) {
      button.setAttribute('aria-pressed', String(Number(button.dataset.k) === settings.smoothing));
    }
    for (const [key, number] of Object.entries(settings)) {
      byId(key).value = String(number);
      byId('v-' + key).textContent = Number.isInteger(number) ? number.toFixed(1) : String(number);
    }
    const {scatter, frames: catchUp, reach} = M.measure(settings);
    byId('scatter').textContent = scatter.toFixed(1);
    byId('catch').textContent = catchUp;
    byId('reach').textContent = (reach * 100).toFixed(1) + '%';
    listFrames();
    draw();
  }

  function pause() {
    playing = false;
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    byId('play').textContent = '播放';
  }

  function play() {
    if (drawing || frames.length < 2) return;
    if (index === frames.length - 1) index = 0;
    playing = true;
    const first = index;
    const begin = performance.now();
    byId('play').textContent = '暂停';
    draw();
    function tick(time) {
      if (!playing) return;
      const next = Math.min(frames.length - 1,
        first + Math.floor(Math.max(0, time - begin) * speed / sampleStep));
      if (index !== next) {
        index = next;
        draw();
      }
      if (index === frames.length - 1) pause();
      else raf = requestAnimationFrame(tick);
    }
    raf = requestAnimationFrame(tick);
  }

  byId('play').onclick = () => playing ? pause() : play();
  byId('speed').onclick = () => {
    const resume = playing;
    pause();
    speed = speed === 1 ? 0.5 : 1;
    byId('speed').textContent = speed + '×';
    if (resume) play();
  };
  seek.oninput = () => {
    if (drawing) return;
    pause();
    index = Number(seek.value);
    draw();
  };
  for (const button of actions('route')) {
    button.onclick = () => {
      if (drawing) return;
      pause();
      route = button.dataset.route;
      points = route === 'custom' ? custom : M.samples(route);
      index = points.length - 1;
      render();
    };
  }

  // Replay at 30 samples/s regardless of the display refresh rate.
  function position(event) {
    const rect = pad.getBoundingClientRect();
    return [M.clamp((event.clientX - rect.left) / rect.width),
            M.clamp((event.clientY - rect.top) / rect.height)];
  }

  function finish() {
    if (!drawing) return;
    const {id, latest} = drawing;
    drawing = null;
    if (custom.length < maxSamples) custom.push(latest);
    if (pad.hasPointerCapture(id)) pad.releasePointerCapture(id);
    index = custom.length - 1;
    render();
  }

  function sample(time) {
    if (!drawing) return;
    const available = Math.min(maxSamples, 1 + Math.floor((time - drawing.begin) / sampleStep));
    if (available > custom.length) {
      while (custom.length < available) custom.push(drawing.latest);
      index = custom.length - 1;
      render();
    }
    if (custom.length >= maxSamples) finish();
    else drawing.raf = requestAnimationFrame(sample);
  }

  // Keyboard input adds one sample per press, using the same normalized coordinates.
  pad.onkeydown = event => {
    if (drawing) return;
    const move = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[event.key];
    if (!move || event.altKey || event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    pause();
    if (route !== 'custom' || custom.length >= maxSamples) custom = [points[index]];
    const step = event.shiftKey ? 0.10 : 0.02;
    custom.push(custom.at(-1).map((value, i) => M.clamp(value + move[i] * step)));
    route = 'custom';
    points = custom;
    index = custom.length - 1;
    render();
  };

  pad.onpointerdown = e => {
    if (drawing || e.button !== 0) return;
    pause();
    pad.setPointerCapture(e.pointerId);
    const latest = position(e);
    drawing = {id: e.pointerId, latest, begin: performance.now()};
    route = 'custom';
    points = custom = [latest];
    index = 0;
    render();
    drawing.raf = requestAnimationFrame(sample);
  };
  pad.onpointermove = e => {
    if (drawing && e.pointerId === drawing.id) drawing.latest = position(e);
  };
  pad.onpointerup = pad.onpointercancel = pad.onlostpointercapture = e => {
    if (!drawing || drawing.id !== e.pointerId) return;
    if (e.type === 'pointerup') drawing.latest = position(e);
    cancelAnimationFrame(drawing.raf);
    finish();
  };
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) return;
    pause();
    if (drawing) {
      cancelAnimationFrame(drawing.raf);
      finish();
    }
  });

  function update(next, label = '参数已修改') {
    settings = M.validate(next);
    revision++;
    message(label);
    render();
  }
  for (const button of actions('k')) {
    button.onclick = () => update({...settings, smoothing: Number(button.dataset.k)});
  }
  for (const key of Object.keys(settings)) {
    byId(key).oninput = e => update({...settings, [key]: Math.round(100 * Number(e.target.value)) / 100});
  }
  byId('reset').onclick = () => update(M.defaults, '已恢复默认参数');
  byId('save').onclick = () => {
    const file = new Blob([JSON.stringify(settings, null, 2) + '\n'], {type: 'application/json'});
    const href = URL.createObjectURL(file);
    const link = document.createElement('a');
    link.href = href;
    link.download = 'gesture-settings.json';
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 30000);
    message('已请求下载 gesture-settings.json');
  };
  byId('open').onclick = () => byId('file').click();
  byId('file').onchange = async event => {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file) return;
    const request = ++revision;
    try {
      if (file.size > 4096) throw Error('文件超过 4 KiB。');
      const text = await file.text();
      if (revision !== request) return;
      update(JSON.parse(text), '已导入设置');
    } catch (error) {
      if (revision === request) message(error instanceof SyntaxError ?
        '读取失败，JSON 格式无效。' : error.message, true);
    }
  };

  // File previews never send a request. Live mode requires a deliberate action on localhost.
  if (['http:', 'https:'].includes(location.protocol) &&
      ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname) &&
      location.pathname === '/gesture_config.html') {
    byId('online').hidden = false;
    async function exchange(save) {
      const request = ++revision;
      byId('apply').disabled = byId('read').disabled = true;
      try {
        const response = await fetch('/api/settings', save ? {
          method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(settings)
        } : {cache: 'no-store'});
        if (request !== revision) return;
        const data = await response.json();
        if (request !== revision) return;
        if (!response.ok || !data.success) throw Error(data.message || '控制台没有接受这组参数。');
        update(data.settings, save ? '已保存到本机控制台。' : '已读取控制台的当前设置。');
      } catch (error) {
        if (request === revision) message('控制台同步失败。' + error.message, true);
      } finally {
        byId('apply').disabled = byId('read').disabled = false;
      }
    }
    byId('read').onclick = () => exchange(false);
    byId('apply').onclick = () => exchange(true);
  }
  render();
})();
