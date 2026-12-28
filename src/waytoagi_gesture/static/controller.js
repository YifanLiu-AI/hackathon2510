/* One vocabulary for the live preview, profile editor and keyboard shortcuts. */
const GestureUI = (() => {
    const labels = {
        pinch: '捏合', middle_tip: '拇指碰中指尖', middle_mid: '拇指碰中指关节',
        fist: '握拳', double_fist: '连续握拳两次', peace: '剪刀手', thumb_up: '点赞',
        thumb_down: '拇指向下', three: '三指', palm: '张掌', pinky: '小拇指'
    };
    const actions = {
        none: '不执行', left_click: '左键单击', right_click: '右键单击', double_click: '双击',
        scroll_up: '向上滚动', scroll_down: '向下滚动', shortcut: '快捷键'
    };
    const numeric = {
        pinch_threshold: '捏合距离', left_threshold: '碰中指尖距离', right_threshold: '碰中指关节距离',
        cooldown: '冷却时间（秒）', double_click_window: '双握拳间隔（秒）', scroll_amount: '滚动量'
    };
    const presets = {
        default: {},
        browser: {pinch: 'ctrl+tab', three: 'ctrl+shift+tab', thumb_down: 'scroll_down'},
        media: {pinch: 'playpause', thumb_up: 'volumeup', thumb_down: 'volumedown', three: 'nexttrack'},
        productivity: {pinch: 'ctrl+s', three: 'ctrl+z', pinky: 'ctrl+shift+z'}
    };

    function preset(name, data) {
        return name === 'custom' ? {...data.profile} : {...data.defaults, ...presets[name]};
    }

    function description(action) {
        return actions[action] || (action || '').toUpperCase();
    }

    function preview(gesture, controls) {
        if (!gesture) return ['等待手部入镜', '让手腕和五指都出现在画面里', ''];
        const {pose, type, shortcut, fired} = gesture;
        const label = labels[pose] || '食指移动';
        const action = shortcut || type || controls.profile?.[pose];
        const detail = action ? description(action) : (controls.mouse_enabled ? '控制光标' : '预览光标');
        if (gesture.message) return [label, detail, '未执行 · ' + detail];
        return [label, detail, type ? (fired ? '已执行 · ' : '仅预览 · ') + detail : ''];
    }

    function renderEditor(document, profile, ranges) {
        const mappings = document.getElementById('mappingRows');
        const fields = document.getElementById('thresholdRows');
        mappings.replaceChildren();
        fields.replaceChildren();
        for (const [key, label] of Object.entries(labels)) {
            const row = document.createElement('div');
            const title = document.createElement('label');
            const select = document.createElement('select');
            const keys = document.createElement('input');
            row.className = 'binding';
            title.textContent = label;
            title.htmlFor = select.id = 'action-' + key;
            select.name = key;
            for (const [id, text] of Object.entries(actions)) select.add(new Option(text, id));
            const value = profile[key];
            select.value = Object.hasOwn(actions, value) ? value : 'shortcut';
            keys.name = key + '_keys';
            keys.maxLength = 48;
            keys.placeholder = '例如 right';
            keys.autocomplete = 'off';
            keys.spellcheck = false;
            keys.setAttribute('aria-label', label + '的快捷键');
            keys.value = select.value === 'shortcut' ? value : '';
            const sync = () => {
                keys.hidden = keys.disabled = select.value !== 'shortcut';
                keys.required = !keys.disabled;
            };
            select.addEventListener('change', sync);
            sync();
            row.append(title, select, keys);
            mappings.append(row);
        }
        for (const [key, text] of Object.entries(numeric)) {
            const field = document.createElement('label');
            const input = document.createElement('input');
            input.type = 'number';
            input.name = key;
            [input.min, input.max] = ranges[key];
            input.step = key === 'scroll_amount' ? '1' : 'any';
            input.required = true;
            input.value = profile[key];
            field.textContent = text;
            field.append(input);
            fields.append(field);
        }
    }

    function readEditor(fields) {
        const result = {};
        for (const key of Object.keys(labels)) {
            const value = fields.get(key);
            result[key] = value === 'shortcut' ? fields.get(key + '_keys').trim() : value;
        }
        for (const key of Object.keys(numeric)) result[key] = Number(fields.get(key));
        return result;
    }

    return {labels, numeric, preset, preview, readEditor, renderEditor};
})();

if (typeof module !== 'undefined') module.exports = GestureUI;
