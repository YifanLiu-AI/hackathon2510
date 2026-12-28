const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');
const root = path.resolve(__dirname, '../src/waytoagi_gesture/static');
const source = name => readFileSync(path.join(root, name), 'utf8');
const ui = require(path.join(root, 'controller.js'));

test('four profiles merge independently with the server defaults', () => {
    const data = {profile: {pinch: 'right'}, defaults: {pinch: 'ctrl+c', middle_tip: 'left_click'}};
    for (const [name, pinch] of Object.entries({
        default: 'ctrl+c', browser: 'ctrl+tab', media: 'playpause', productivity: 'ctrl+s'
    })) {
        const profile = ui.preset(name, data);
        assert.equal(profile.pinch, pinch);
        assert.equal(profile.middle_tip, 'left_click');
        profile.pinch = 'left';
    }
    assert.deepEqual(ui.preset('custom', data), {pinch: 'right'});
    assert.equal(data.defaults.pinch, 'ctrl+c');
});

test('all 11 bindings and six numerical controls survive form submission', () => {
    const fields = new Map(Object.keys(ui.labels).map(key => [key, 'none']));
    for (const key of Object.keys(ui.numeric)) fields.set(key, '0.05');
    fields.set('pinch', 'shortcut').set('pinch_keys', ' right ').set('scroll_amount', '3');
    fields.set('middle_mid', 'right_click');
    const result = ui.readEditor(fields);
    assert.equal(Object.keys(result).length, 17);
    assert.equal(result.scroll_amount, 3);
    assert.equal(result.left_threshold, 0.05);
    assert.equal(result.pinch, 'right');
    assert.equal(result.middle_mid, 'right_click');
});

test('preview and dispatched events have distinct labels', () => {
    const gesture = {pose: 'pinch', type: 'shortcut', shortcut: 'right', fired: false};
    assert.deepEqual(ui.preview(gesture, {}), ['捏合', 'RIGHT', '仅预览 · RIGHT']);
    assert.equal(ui.preview({...gesture, fired: true}, {})[2], '已执行 · RIGHT');
    assert.equal(ui.preview({...gesture, shortcut:'playpause', message:'本机不支持 playpause'}, {})[2],
        '未执行 · PLAYPAUSE');
    assert.equal(ui.preview({pose: 'peace'}, {profile: {peace: 'right_click'}})[1], '右键单击');
    assert.equal(ui.preview(null, {})[2], '');
});

test('the console connects, shows frames, pauses with Esc and blocks its shortcut feedback loop', async () => {
    const nodes = {};
    const posts = [];
    const handlers = {};
    const listeners = {};
    for (const [, id] of source('index.html').matchAll(/\bid="([^"]+)"/g)) {
        assert.ok(!(id in nodes), id);
        nodes[id] = {
            style: {}, classList: {contains: () => false},
            addEventListener() {}, setAttribute() {}, removeAttribute() {}, querySelector() {return {};}
        };
    }
    const sandbox = vm.createContext({
        document: {
            getElementById(id) { assert.ok(nodes[id], id); return nodes[id]; },
            addEventListener(name, callback) {listeners[name] = callback;}
        },
        io: () => ({on(name, handler) {handlers[name] = handler;}}),
        fetch: async (url, args) => {
            if (args?.method === 'POST') posts.push(url);
            return {json: async () => ({success:false})};
        },
        window: {location:{origin:'http://localhost'}, getSelection: () => null},
        clearTimeout() {}, setTimeout() {}
    });
    for (const file of ['controller.js', 'settings_writer.js', 'app.js']) {
        vm.runInContext(source(file), sandbox, {filename:file});
    }
    handlers.connect();
    const controls = {running:true, keyboard_enabled:true, mouse_enabled:false,
        keyboard_available:true, mouse_available:true, profile:{pinch:'right'}};
    handlers.control_status(controls);
    assert.equal(nodes.btnKeyboard.textContent, '停用键盘');
    handlers.video_frame({controls, image:'test', gesture:{pose:'pinch', type:'shortcut', shortcut:'right', fired:true}});
    assert.equal(nodes.lastEvent.textContent, '已执行 · RIGHT');
    listeners.keydown({key:'c', ctrlKey:true});
    assert.deepEqual(posts, []);
    listeners.keydown({key:'Escape'});
    assert.deepEqual(posts, ['/api/controls/disarm']);
    const paused = {...controls, keyboard_enabled:false, profile:{pinch:'playpause'}};
    const message = '本机不支持 playpause，已暂停键鼠。请在「手势配置」中更换快捷键。';
    handlers.control_status({...paused, message});
    handlers.video_frame({controls:paused, gesture:{pose:'pinch', type:'shortcut',
        shortcut:'playpause', fired:false, message}});
    assert.equal(nodes.lastEvent.textContent, '未执行 · PLAYPAUSE');
    assert.equal(nodes.notice.textContent, message);
    assert.equal(nodes.btnKeyboard.textContent, '启用键盘');
    handlers.disconnect();
    assert.ok(nodes.videoCanvas.hidden && nodes.btnKeyboard.disabled);
});
