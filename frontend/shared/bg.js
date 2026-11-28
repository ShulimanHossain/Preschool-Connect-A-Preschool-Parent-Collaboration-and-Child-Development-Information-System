export function initBlueWhiteBg(container = document.body) {
  if (!container || document.querySelector('#p-bg-canvas')) return;

  const decor = document.createElement('div');
  decor.className = 'p-bg-decor';
  decor.setAttribute('aria-hidden', 'true');
  decor.innerHTML = `
    <div class="p-bg-grid"></div>
    <span class="p-bg-aurora aurora-1"></span>
    <span class="p-bg-aurora aurora-2"></span>
    <canvas id="p-bg-canvas"></canvas>
  `;
  container.prepend(decor);

  const canvas = decor.querySelector('#p-bg-canvas');
  if (!canvas || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  let width = 0, height = 0, dpr = 1, rafId = 0;
  const pointer = { x: -9999, y: -9999, active: false };
  const palette = ['37, 99, 235', '29, 95, 167', '59, 130, 246'];
  const nodes = Array.from({ length: 30 }, (_, i) => ({
    x: Math.random(),
    y: Math.random(),
    vx: (Math.random() - 0.5) * 0.00022,
    vy: (Math.random() - 0.5) * 0.00022,
    r: 2.0 + (i % 3) * 0.8,
    rgb: palette[i % palette.length],
  }));

  const resize = () => {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };

  window.addEventListener('resize', resize);
  window.addEventListener('pointermove', e => {
    pointer.x = e.clientX;
    pointer.y = e.clientY;
    pointer.active = true;
  }, { passive: true });
  window.addEventListener('pointerleave', () => { pointer.active = false; });

  const drawWave = (time, yBase, amp, freq, speed, color) => {
    ctx.beginPath();
    ctx.moveTo(0, height);
    for (let x = 0; x <= width; x += 24) {
      const y = yBase
        + Math.sin(x * freq + time * speed) * amp
        + Math.cos(x * freq * 0.55 - time * speed * 0.7) * (amp * 0.45);
      ctx.lineTo(x, y);
    }
    ctx.lineTo(width, height);
    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();
  };

  const frame = now => {
    if (!document.hidden) {
      const t = now * 0.001;
      ctx.clearRect(0, 0, width, height);

      drawWave(t, height * 0.78, 22, 0.0032, 0.4, 'rgba(59, 130, 246, 0.055)');
      drawWave(t + 1.8, height * 0.84, 18, 0.0041, 0.32, 'rgba(37, 99, 235, 0.05)');
      drawWave(t + 3.4, height * 0.9, 14, 0.005, 0.46, 'rgba(29, 95, 167, 0.045)');

      const px = nodes.map(n => {
        n.x += n.vx;
        n.y += n.vy;
        if (n.x < 0 || n.x > 1) n.vx *= -1;
        if (n.y < 0 || n.y > 1) n.vy *= -1;
        return { x: n.x * width, y: n.y * height, r: n.r, rgb: n.rgb };
      });

      for (let i = 0; i < px.length; i++) {
        const a = px[i];
        for (let j = i + 1; j < px.length; j++) {
          const b = px[j];
          const dist = Math.hypot(a.x - b.x, a.y - b.y);
          if (dist < 165) {
            ctx.strokeStyle = `rgba(37, 99, 235, ${(1 - dist / 165) * 0.16})`;
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();
          }
        }
        if (pointer.active) {
          const pDist = Math.hypot(a.x - pointer.x, a.y - pointer.y);
          if (pDist < 185) {
            ctx.strokeStyle = `rgba(37, 99, 235, ${(1 - pDist / 185) * 0.42})`;
            ctx.lineWidth = 1.3;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(pointer.x, pointer.y);
            ctx.stroke();
          }
        }

        ctx.fillStyle = `rgba(${a.rgb}, 0.15)`;
        ctx.beginPath();
        ctx.arc(a.x, a.y, a.r * 1.9, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = `rgba(${a.rgb}, 0.55)`;
        ctx.beginPath();
        ctx.arc(a.x, a.y, a.r, 0, Math.PI * 2);
        ctx.fill();
      }

      if (pointer.active) {
        const pulse = 10 + Math.sin(t * 3.5) * 2.5;
        const glow = ctx.createRadialGradient(pointer.x, pointer.y, 1, pointer.x, pointer.y, 24);
        glow.addColorStop(0, 'rgba(37, 99, 235, 0.32)');
        glow.addColorStop(0.6, 'rgba(59, 130, 246, 0.12)');
        glow.addColorStop(1, 'rgba(37, 99, 235, 0)');
        ctx.fillStyle = glow;
        ctx.beginPath();
        ctx.arc(pointer.x, pointer.y, 24, 0, Math.PI * 2);
        ctx.fill();

        ctx.strokeStyle = 'rgba(37, 99, 235, 0.55)';
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.arc(pointer.x, pointer.y, pulse, 0, Math.PI * 2);
        ctx.stroke();

        ctx.fillStyle = 'rgba(37, 99, 235, 0.88)';
        ctx.beginPath();
        ctx.arc(pointer.x, pointer.y, 3.5, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    rafId = window.requestAnimationFrame(frame);
  };

  resize();
  rafId = window.requestAnimationFrame(frame);
  window.addEventListener('beforeunload', () => window.cancelAnimationFrame(rafId));
}
