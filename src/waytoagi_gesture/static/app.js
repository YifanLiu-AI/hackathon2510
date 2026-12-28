/**
 * WayToAGI Gesture Control frontend
 */

const state = {
    cameraRunning: false,
    mouseEnabled: false,
    keyboardEnabled: false,
    flipped: true,
    connected: false
};

const socket = io(window.location.origin);

const elements = {
    videoCanvas: document.getElementById('videoCanvas'),
    loading: document.getElementById('loading'),
    btnCamera: document.getElementById('btnCamera'),
    btnMouse: document.getElementById('btnMouse'),
    statusCamera: document.getElementById('statusCamera'),
    statusMouse: document.getElementById('statusMouse'),
    statusFPS: document.getElementById('statusFPS'),
    fpsText: document.getElementById('fpsText'),
    gestureHint: document.getElementById('gestureHint'),
    settingsPanel: document.getElementById('settingsPanel'),
    smoothing: document.getElementById('smoothing'),
    powerFactor: document.getElementById('powerFactor'),
    edgeBoost: document.getElementById('edgeBoost'),
    smoothingValue: document.getElementById('smoothingValue'),
    powerValue: document.getElementById('powerValue'),
    edgeValue: document.getElementById('edgeValue')
};

const api = {
    async getSettings() {
        const res = await fetch('/api/settings');
        return res.json();
    },
    async updateSettings(payload) {
        const res = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        return res.json();
    },
    async post(path) {
        const res = await fetch(path, { method: 'POST' });
        return res.json();
    }
};

function applySettingsToUI(settings) {
    elements.smoothing.value = settings.smoothing;
    elements.powerFactor.value = settings.power_factor;
    elements.edgeBoost.value = settings.edge_boost;
    elements.smoothingValue.textContent = Number(settings.smoothing).toFixed(2);
    elements.powerValue.textContent = Number(settings.power_factor).toFixed(2);
    elements.edgeValue.textContent = Number(settings.edge_boost).toFixed(2);
}

const byId = id => document.getElementById(id);
const dialog = byId('profileDialog');
const form = byId('profileForm');
let profileData;
let noticeTimer;
let eventTimer;

function notify(text) {
    clearTimeout(noticeTimer);
    byId('notice').textContent = text;
    noticeTimer = setTimeout(() => { byId('notice').textContent = ''; }, 4200);
}

function showControls(data) {
    if (typeof data.running !== 'boolean') return;
    state.cameraRunning = data.running;
    state.mouseEnabled = data.mouse_enabled;
    state.keyboardEnabled = data.keyboard_enabled;
    state.flipped = data.flipped;
    const status = (id, active) => byId(id).className = 'status-dot ' + (active ? 'active' : 'inactive');
    status('statusCamera', data.running);
    elements.btnCamera.textContent = data.running ? '停止摄像头' : '启动摄像头';
    elements.btnCamera.className = data.running ? 'btn btn-danger' : 'btn btn-primary';
    for (const [key, id, label] of [['mouse', 'Mouse', '鼠标'], ['keyboard', 'Keyboard', '键盘']]) {
        const enabled = data[key + '_enabled'];
        const available = data[key + '_available'];
        const button = byId('btn' + id);
        status('status' + id, enabled);
        button.disabled = !data.running || !available;
        button.textContent = !available ? label + '仅预览' : (enabled ? '停用' : '启用') + label;
        button.title = !available ? '检查本机桌面权限、配置和 PyAutoGUI 依赖' : '';
        button.className = enabled ? 'btn btn-success' : 'btn btn-secondary';
        button.setAttribute('aria-pressed', String(enabled));
    }
    byId('pause').hidden = !data.keyboard_enabled && !data.mouse_enabled;
    byId('welcome').hidden = data.running;
    elements.gestureHint.style.display = data.running && !elements.settingsPanel.classList.contains('active') ? 'block' : 'none';
    if (!data.running) {
        elements.videoCanvas.hidden = true;
        elements.videoCanvas.removeAttribute('src');
        elements.fpsText.textContent = 'FPS: 0';
        status('statusFPS', false);
        byId('lastEvent').textContent = '';
    }
}

socket.on('connect', () => {
    state.connected = true;
    hideLoading();
});
socket.on('control_status', (data) => {
    showControls(data);
    if (data.message) notify(data.message);
});
socket.on('disconnect', () => {
    state.connected = false;
    showControls({running: false, mouse_enabled: false, keyboard_enabled: false});
    showLoading('连接断开，正在重连…');
});
socket.on('connect_error', () => showLoading('正在连接本机服务，请检查终端…'));
socket.on('video_frame', (data) => {
    if (!state.cameraRunning || !data.controls?.running) return;
    if (data.image) {
        elements.videoCanvas.src = 'data:image/jpeg;base64,' + data.image;
        elements.videoCanvas.hidden = false;
    }
    if (data.fps !== undefined) {
        elements.fpsText.textContent = 'FPS: ' + data.fps;
        elements.statusFPS.className = data.fps > 20 ? 'status-dot active' : 'status-dot inactive';
    }
    const [pose, action, result] = GestureUI.preview(data.gesture, data.controls);
    byId('poseName').textContent = pose;
    byId('gestureAction').textContent = action;
    if (result) {
        clearTimeout(eventTimer);
        byId('lastEvent').textContent = result;
        eventTimer = setTimeout(() => { byId('lastEvent').textContent = ''; }, 1600);
    }
});

async function command(path) {
    try {
        const result = await api.post(path);
        showControls(result);
        if (result.message) notify(result.message);
        return result.success;
    } catch {
        notify('操作未确认，请检查本机服务');
        return false;
    }
}

async function toggleCamera() {
    if (elements.btnCamera.disabled) return;
    elements.btnCamera.disabled = true;
    if (!state.cameraRunning) showLoading('正在启动摄像头…');
    await command(state.cameraRunning ? '/api/camera/stop' : '/api/camera/start');
    elements.btnCamera.disabled = false;
    if (state.connected) hideLoading();
}
function toggleMouse() { return command('/api/mouse/toggle'); }
function toggleKeyboard() { return command('/api/keyboard/toggle'); }
function toggleFlip() { return command('/api/settings/flip'); }
function pauseControls() { return command('/api/controls/disarm'); }
function toggleSettings() {
    const visible = elements.settingsPanel.classList.toggle('active');
    elements.gestureHint.style.display = !visible && state.cameraRunning ? 'block' : 'none';
}

byId('editProfile').onclick = async () => {
    if ((state.mouseEnabled || state.keyboardEnabled) && !await pauseControls()) return;
    try {
        const res = await fetch('/api/gestures', {cache: 'no-store'});
        if (!res.ok) throw new Error();
        profileData = await res.json();
        GestureUI.renderEditor(document, profileData.profile, profileData.ranges);
        byId('preset').value = 'custom';
        byId('profileNote').textContent = '保存后请重新启用需要的控制。';
        dialog.showModal();
    } catch {
        notify('无法读取手势配置，请检查本机服务');
    }
};
byId('closeProfile').onclick = () => dialog.close();
byId('preset').onchange = event => {
    const next = GestureUI.preset(event.target.value, profileData);
    GestureUI.renderEditor(document, next, profileData.ranges);
    byId('profileNote').textContent = event.target.value === 'media'
        ? '本机不支持媒体键时，请改用播放器自己的快捷键。例如用 space 暂停。'
        : '保存后生效。选择「当前配置」可以撤回本次修改。';
};
form.addEventListener('submit', async event => {
    event.preventDefault();
    const button = form.querySelector('[type=submit]');
    button.disabled = true;
    try {
        const res = await fetch('/api/gestures', {
            method: 'PUT', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(GestureUI.readEditor(new FormData(form)))
        });
        const data = await res.json();
        if (!data.success) {
            byId('profileNote').textContent = data.message;
            return;
        }
        showControls(data);
        dialog.close();
        notify(data.message);
    } catch {
        byId('profileNote').textContent = '保存未确认，请重新打开配置查看。';
    } finally {
        button.disabled = false;
    }
});

function showLoading(message = '正在加载...') {
    elements.loading.style.display = 'block';
    elements.loading.querySelector('p').textContent = message;
}

function hideLoading() {
    elements.loading.style.display = 'none';
}

const savedState = document.getElementById('savedState');
const retry = document.getElementById('saveAgain');
const writer = createSettingsWriter(api.updateSettings, (state, message) => {
    retry.hidden = state !== 'error';
    savedState.textContent = state === 'saved' ? '已保存' :
        state === 'saving' ? '正在保存…' : '未保存。' + message;
});
retry.onclick = writer.flush;

elements.smoothing.addEventListener('input', (e) => {
    const value = parseFloat(e.target.value);
    elements.smoothingValue.textContent = value.toFixed(2);
    writer.change({ smoothing: value });
});

elements.powerFactor.addEventListener('input', (e) => {
    const value = parseFloat(e.target.value);
    elements.powerValue.textContent = value.toFixed(2);
    writer.change({ power_factor: value });
});

elements.edgeBoost.addEventListener('input', (e) => {
    const value = parseFloat(e.target.value);
    elements.edgeValue.textContent = value.toFixed(2);
    writer.change({ edge_boost: value });
});

document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        if (state.mouseEnabled || state.keyboardEnabled) pauseControls();
        return;
    }
    if (state.keyboardEnabled || dialog.open || !state.connected) return;
    if (e.repeat || e.target.isContentEditable || e.target.matches?.('input, textarea, select')) return;
    if (window.getSelection()?.toString()) return;
    if ((e.ctrlKey || e.metaKey) && e.key === 'm') {
        e.preventDefault();
        if (state.cameraRunning && !elements.btnMouse.disabled) {
            toggleMouse();
        }
    }

    if ((e.ctrlKey || e.metaKey) && e.key === 'c') {
        e.preventDefault();
        toggleCamera();
    }

    if ((e.ctrlKey || e.metaKey) && e.key === 'f') {
        e.preventDefault();
        toggleFlip();
    }

    if ((e.ctrlKey || e.metaKey) && e.key === 's') {
        e.preventDefault();
        toggleSettings();
    }
});

let loadNumber = 0;
async function refreshSettings() {
    if (writer.dirty()) return;
    const version = writer.version();
    const number = ++loadNumber;
    try {
        const response = await api.getSettings();
        if (response.success && number === loadNumber && writer.version() === version) {
            applySettingsToUI(response.settings);
            savedState.textContent = '已同步控制台设置';
        }
    } catch (error) {
        if (number === loadNumber && writer.version() === version) {
            savedState.textContent = '无法读取设置，请检查本机服务。';
        }
    }
}

document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refreshSettings();
});
refreshSettings();
