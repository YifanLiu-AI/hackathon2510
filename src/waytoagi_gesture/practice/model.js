/* Pixel math shared with the camera-free tests. See ../mapping.py for live mode. */
const GestureModel = (() => {
  'use strict';
  const W = 1280;
  const H = 720;
  const fps = 30;
  const limits = {smoothing: [0.1, 0.9], power_factor: [1, 3], edge_boost: [1, 3]};
  const defaults = Object.freeze({smoothing: 0.3, power_factor: 2, edge_boost: 1.5});
  const clamp = x => Math.max(0, Math.min(1, x));

  function validate(data) {
    if (!data || typeof data !== 'object' || Array.isArray(data) ||
        Object.keys(data).length !== 3 || Object.keys(data).some(k => !Object.hasOwn(limits, k))) {
      throw Error('需要包含 smoothing、power_factor 和 edge_boost 的三个参数。');
    }
    const profile = {};
    for (const [key, [low, high]] of Object.entries(limits)) {
      const value = data[key];
      if (!Number.isFinite(value) || value < low || value > high) {
        throw Error(key + ' 需要 ' + low + ' 到 ' + high + ' 之间的数字。');
      }
      profile[key] = value;
    }
    return profile;
  }

  function target([x, y], profile) {
    const dx = x - 0.5;
    const dy = y - 0.5;
    const d = Math.sqrt(dx * dx + dy * dy);
    if (d < 0.05) return null;
    const k = d < 0.3 ? (d / 0.3) ** profile.power_factor : 1 + (d - 0.3) * profile.edge_boost;
    return [Math.trunc(W * clamp(0.5 + dx * k)), Math.trunc(H * clamp(0.5 + dy * k))];
  }

  function follow(previous, goal, smoothing) {
    if (!goal) return previous;
    if (!previous) return goal;
    return previous.map((v, i) => Math.trunc(v + smoothing * (goal[i] - v)));
  }

  function replay(points, profile) {
    let cursor = null;
    return points.map(point => {
      const goal = target(point, profile);
      cursor = follow(cursor, goal, profile.smoothing);
      return {finger: [point[0] * W, point[1] * H], goal, cursor};
    });
  }

  function jitter(i) {
    return [
      0.72 + 0.009 * Math.sin(i * 1.2) + 0.005 * Math.cos(i * 2.7),
      0.46 + 0.015 * Math.cos(i * 1.8) - 0.006 * Math.sin(i * 1.05)
    ];
  }

  function samples(name) {
    if (name === 'loops') {
      return Array.from({length: 181}, (_, i) => {
        const t = -Math.PI / 2 + 2 * Math.PI * i / 180;
        return [0.5 + 0.326 * Math.sin(t), 0.5 + 0.253 * Math.sin(2 * t)];
      });
    }
    if (name === 'stop') {
      return Array.from({length: 136}, (_, i) => {
        if (i >= 46) return jitter(i - 46);
        const x = clamp((i - 14) / 31);
        const u = x * x * (3 - 2 * x);
        return [0.17 + 0.55 * u, 0.74 - 0.28 * u];
      });
    }
    if (name === 'edges') {
      const corners = [[0.12, 0.5], [0.5, 0.12], [0.88, 0.5], [0.5, 0.88], [0.12, 0.5]];
      return Array.from({length: 180}, (_, i) => {
        const segment = Math.floor(i / 45);
        const blend = clamp((i % 45 - 5) / 31);
        const end = corners[segment + 1];
        return corners[segment].map((v, axis) => v + blend * (end[axis] - v));
      });
    }
    throw Error('未找到该轨迹。');
  }

  // These probes are fixed. The same inputs make profile-to-profile comparisons meaningful.
  function measure(profile) {
    const still = replay(Array.from({length: 90}, (_, i) => jitter(i)), profile)
      .slice(30).map(point => point.cursor);
    const mean = [0, 1].map(k => still.reduce((sum, p) => sum + p[k], 0) / still.length);
    const scatter = Math.sqrt(still.reduce(
      (sum, [x, y]) => sum + (x - mean[0]) ** 2 + (y - mean[1]) ** 2, 0
    ) / still.length);
    let current = target([0.2, 0.5], profile);
    const to = target([0.8, 0.5], profile);
    const tolerance = (to[0] - current[0]) * 0.05;
    let frames = 0;
    while (Math.abs(to[0] - current[0]) > tolerance && frames < fps * 4) {
      frames++;
      current = follow(current, to, profile.smoothing);
    }
    const reach = target([0.88, 0.5], profile)[0] / W;
    return {scatter, frames, reach};
  }

  return {W, H, fps, limits, defaults, clamp, validate, target, follow, replay, samples, measure};
})();

if (typeof module !== 'undefined' && module.exports) module.exports = GestureModel;
