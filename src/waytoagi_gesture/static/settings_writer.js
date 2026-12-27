/* Coalesce neighboring slider edits and preserve their order across slow requests. */
function createSettingsWriter(send, show, wait = 150) {
    let pending = {};
    let timer;
    let writing = false;
    let revision = 0;
    const dirty = () => writing || Object.keys(pending).length > 0;

    async function flush() {
        clearTimeout(timer);
        if (!dirty() || writing) return;
        const batch = pending;
        pending = {};
        writing = true;
        try {
            const response = await send(batch);
            if (!response.success) throw Error(response.message || '保存失败');
        } catch (error) {
            pending = {...batch, ...pending};
            writing = false;
            clearTimeout(timer);
            show('error', error.message);
            return;
        }
        writing = false;
        if (dirty()) return flush();
        show('saved');
    }

    function change(values) {
        revision++;
        Object.assign(pending, values);
        show('saving');
        clearTimeout(timer);
        timer = setTimeout(flush, wait);
    }

    return {change, flush, dirty, version: () => revision};
}

if (typeof module !== 'undefined' && module.exports) module.exports = createSettingsWriter;
