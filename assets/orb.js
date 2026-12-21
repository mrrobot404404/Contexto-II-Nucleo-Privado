// Superficie de líneas de latitud proyectadas, sin dependencias ni recursos externos.
(() => {
  const canvas = document.querySelector('#orb');
  const ctx = canvas.getContext('2d');
  const { sin, cos, PI } = Math;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let width = 0, visible = false, frameId = 0, last = 0;
  let seed = 37;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const stars = Array.from({length: 180}, () => [random() * 2 * PI, 70 + 36 * random(), random()]);

  function glow(radius, colors, x=0, y=0) {
    const gradient = ctx.createRadialGradient(x, y, 0, x, y, radius);
    for (const [stop, color] of colors) gradient.addColorStop(stop, color);
    ctx.fillStyle = gradient;
    ctx.fillRect(x-radius, y-radius, 2*radius, 2*radius);
  }
  function draw(t) {
    if (!width) return;
    ctx.setTransform(width/220, 0, 0, width/220, width/2, width/2);
    ctx.clearRect(-110, -110, 220, 220);
    const light = document.documentElement.dataset.theme === 'light';
    ctx.globalCompositeOperation = 'source-over';
    glow(109, [[0,'#5222ed88'],[.48,'#693df667'],[.7,'#6c3cff38'],[1,'#5514ff00']]);
    glow(76, [[0,'#251953'],[.68,'#3a1a89'],[.94,'#5525da88'],[1,'#642aed00']]);
    ctx.globalCompositeOperation = 'lighter';
    const tilt = .32 + .17 * sin(t * .62);
    ctx.rotate(-.43);
    for (let index=0; index<86; index++) {
      const latitude = PI * ((index + .5)/86 - .5);
      const u = sin(latitude), v = cos(latitude);
      const phase = 4.1 * u + .6 * t;
      const highlight = .5 + .5 * cos(phase * 1.6);
      ctx.strokeStyle = 'rgba(' + Math.round(115+76*highlight) + ',100,255,' + (.25+.28*highlight) + ')';
      ctx.lineWidth = .44 + .25 * highlight;
      ctx.beginPath();
      for (let j=0; j<=144; j++) {
        const a = j * PI / 72, b = a + phase;
        const r = 70 + 7 * sin(2*b + .4*t)*v*v + 3.8*cos(3*a - 5*u + t*.31)*v;
        const x = r * v * cos(a), z = r * v * sin(a);
        const y = 70*u + 15*v*v*sin(b*2 + cos(a)*1.35) + 4*v*sin(3*a - t*.3);
        const screenY = y*cos(tilt) - z*sin(tilt);
        const depth = y*sin(tilt)+z*cos(tilt);
        const p = 1 + depth/860;
        ctx.lineTo(x*p,screenY*p);
        if ((j+index)%5 === 0 && depth > 0) {
          ctx.fillStyle = 'rgba(200,170,255,'+(.18 + depth/120)+')';
          ctx.fillRect(x*p-.45,screenY*p-.45,.9,.9);
        }
      }
      ctx.stroke();
    }
    glow(53, [[0,'#ab74ff68'],[.6,'#6440f624'],[1,'#3e38ff00']],-19,-24);
    glow(41, [[0,'#6834ff72'],[1,'#3c20ff00']],26,39);
    if (light) ctx.globalCompositeOperation='source-over';
    for (const [a, distance, size] of stars) {
      const angle = a + t*.048*(size+.2);
      ctx.fillStyle = 'rgba(145,111,255,' + (.26+.55*size) + ')';
      ctx.fillRect(distance*cos(angle),distance*sin(angle),size+.2,size+.2);
    }
    ctx.globalCompositeOperation='source-over';
  }
  function frame(ms) {
    if (!visible || document.hidden) return;
    const animate = !reduced.matches && document.documentElement.dataset.motion !== 'off';
    if (ms-last>=55 || !last) {
      draw(animate ? ms / 2600 : 1);
      last = ms;
    }
    if (animate) frameId=requestAnimationFrame(frame);
  }
  function refresh() {
    cancelAnimationFrame(frameId);
    last=0;
    width = Math.min(820,Math.round(canvas.clientWidth * Math.max(2,devicePixelRatio)));
    if (width !== canvas.width) canvas.width = canvas.height = width;
    frameId=requestAnimationFrame(frame);
  }
  new ResizeObserver(refresh).observe(canvas);
  new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;refresh()}).observe(canvas);
  new MutationObserver(refresh).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme','data-motion']});
  document.addEventListener('visibilitychange',refresh);
  reduced.addEventListener('change',refresh);
})();
