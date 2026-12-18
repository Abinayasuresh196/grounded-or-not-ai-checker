import { useEffect, useRef } from 'react'

// A self-contained perspective projection of a point cloud and orbital rings.
// Canvas renders locally, with no WebGL library, network requests or 3D assets.
export default function Orb({ analyzing, report }) {
  const canvasRef = useRef(null)
  const wrapRef = useRef(null)
  const state = useRef({ analyzing, report })
  useEffect(() => { state.current = { analyzing, report } }, [analyzing, report])

  useEffect(() => {
    const canvas = canvasRef.current
    const wrap = wrapRef.current
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    let width = 1, height = 1, frame = 0, last = 0, onScreen = true
    let mouse = { x: 0, y: 0 }, tilt = { x: 0, y: 0 }
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
    let points = []
    const golden = Math.PI * (3 - Math.sqrt(5))
    for (let i = 0; i < 610; i++) {
      const y = 1 - (i / 609) * 2
      const r = Math.sqrt(1 - y*y)
      const phi = i * golden
      points.push({ x: Math.cos(phi)*r, y, z: Math.sin(phi)*r, i })
    }
    const resize = () => {
      const rect = wrap.getBoundingClientRect()
      width = rect.width
      height = rect.height
      const ratio = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.max(1, width * ratio)
      canvas.height = Math.max(1, height * ratio)
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
      if (motion.matches) draw(performance.now())
    }
    const observer = new ResizeObserver(resize)
    const move = (e) => {
      const rect = wrap.getBoundingClientRect()
      mouse.x = (e.clientX - rect.left - width/2) / width
      mouse.y = (e.clientY - rect.top - height/2) / height
    }
    const leave = () => { mouse = { x: 0, y: 0 } }
    const rotate = (p, ax, ay, az=0) => {
      const x1 = p.x * Math.cos(ay) + p.z * Math.sin(ay)
      const z1 = -p.x * Math.sin(ay) + p.z * Math.cos(ay)
      const y1 = p.y * Math.cos(ax) - z1 * Math.sin(ax)
      const z2 = p.y * Math.sin(ax) + z1 * Math.cos(ax)
      return { x: x1 * Math.cos(az) - y1 * Math.sin(az),
               y: x1 * Math.sin(az) + y1 * Math.cos(az), z: z2 }
    }
    function draw(now) {
      frame = 0
      if (!onScreen) return
      if (now-last < 16 && !motion.matches) { frame=requestAnimationFrame(draw); return }
      last=now
      const t = motion.matches ? 0.8 : now * 0.00024
      const active = state.current.analyzing
      tilt.x += (mouse.x - tilt.x) * .04
      tilt.y += (mouse.y - tilt.y) * .04
      const cx = width * .50, cy = height * .48
      const radius = Math.min(width * .235, height * .32)
      ctx.clearRect(0,0,width,height)
      const project = (p) => {
        const factor = 3.7/(3.7-p.z)
        return { x: cx+p.x*radius*factor, y: cy+p.y*radius*factor, z:p.z, factor }
      }
      const glow = ctx.createRadialGradient(cx,cy,radius*.10,cx,cy,radius*1.95)
      glow.addColorStop(0, active ? 'rgba(200,114,48,.28)' : 'rgba(156,86,39,.22)')
      glow.addColorStop(.48,'rgba(144,72,20,.08)')
      glow.addColorStop(1,'rgba(144,72,20,0)')
      ctx.fillStyle=glow
      ctx.fillRect(0,0,width,height)
      // A subtle lit core creates the appearance of volume behind the particles.
      let sphere = ctx.createRadialGradient(cx-radius*.41,cy-radius*.37,radius*.02,cx,cy,radius)
      sphere.addColorStop(0,'rgba(239,181,106,.36)')
      sphere.addColorStop(.55,'rgba(155,77,25,.15)')
      sphere.addColorStop(1,'rgba(64,31,12,.02)')
      ctx.fillStyle=sphere
      ctx.beginPath();ctx.arc(cx,cy,radius,0,Math.PI*2);ctx.fill()
      // Multiple orbital planes are projected independently in perspective.
      for (let r=0; r<4; r++) {
        const size=1.25+r*.16
        ctx.beginPath()
        for (let i=0;i<=170;i++) {
          const angle=i/170*Math.PI*2
          const p=project(rotate({x:Math.cos(angle)*size,y:0,z:Math.sin(angle)*size},
            .48+r*.38+tilt.y*.5,.22+t*.11+r*.40,-.84+r*.49))
          i===0?ctx.moveTo(p.x,p.y):ctx.lineTo(p.x,p.y)
        }
        ctx.strokeStyle=r===0?'rgba(243,204,139,.57)':'rgba(208,140,72,.20)'
        ctx.lineWidth=r===0?1:.65
        ctx.stroke()
        // Bright "fact" nodes orbit the central evidence field.
        const angle=t*(active?2.4:1.2)+r*1.7
        const node=project(rotate({x:Math.cos(angle)*size,y:0,z:Math.sin(angle)*size},
          .48+r*.38+tilt.y*.5,.22+t*.11+r*.40,-.84+r*.49))
        ctx.shadowBlur=14;ctx.shadowColor='#fac27c';ctx.fillStyle='#fce0a6'
        ctx.beginPath();ctx.arc(node.x,node.y,2.1+r*.22,0,Math.PI*2);ctx.fill();ctx.shadowBlur=0
      }
      const projected=points.map(point=>{
        const p=rotate(point,.30+tilt.y*.65,t*(active?1.65:.75)+tilt.x*.7,-.18)
        return {...project(p),i:point.i}
      }).sort((a,b)=>a.z-b.z)
      for (const p of projected) {
        const depth=(p.z+1)/2
        const pulse=.82+.18*Math.sin(t*3+p.i*.113)
        ctx.fillStyle='rgba(247,197,126,'+((.16+depth*.73)*pulse)+')'
        ctx.beginPath();ctx.arc(p.x,p.y,(.48+depth*1.22)*p.factor,0,Math.PI*2);ctx.fill()
      }
      // Highlight one rotating longitude/latitude as a visual scan line.
      for (let k=0;k<3;k++){
        ctx.beginPath()
        for(let i=0;i<=110;i++){
          const a=i/110*Math.PI*2
          const v={x:Math.cos(a),y:Math.sin(a),z:0}
          const p=project(rotate(v,.3+t*.28+k*.64,t*.65+k*.95,-.18))
          i===0?ctx.moveTo(p.x,p.y):ctx.lineTo(p.x,p.y)
        }
        ctx.strokeStyle='rgba(238,172,87,.16)';ctx.lineWidth=.6;ctx.stroke()
      }
      if (!motion.matches) frame=requestAnimationFrame(draw)
    }
    observer.observe(wrap)
    const visibility = new IntersectionObserver(entries => {
      onScreen = entries[0].isIntersecting
      if (onScreen && motion.matches) draw(performance.now())
      else if (onScreen && !frame) frame = requestAnimationFrame(draw)
    })
    visibility.observe(wrap)
    wrap.addEventListener('pointermove', move)
    wrap.addEventListener('pointerleave', leave)
    const onMotion = () => { cancelAnimationFrame(frame); draw(performance.now()) }
    motion.addEventListener('change',onMotion)
    resize()
    if (!motion.matches) frame=requestAnimationFrame(draw)
    return () => {
      cancelAnimationFrame(frame); observer.disconnect(); visibility.disconnect()
      wrap.removeEventListener('pointermove',move);wrap.removeEventListener('pointerleave',leave)
      motion.removeEventListener('change',onMotion)
    }
  }, [])

  return <div ref={wrapRef} className={`orb-scene ${analyzing ? 'orb-active' : ''}`} aria-hidden="true">
    <div className="orb-grid" />
    <div className="orbit-guide orbit-guide-a" />
    <div className="orbit-guide orbit-guide-b" />
    <canvas ref={canvasRef} />
    <div className="orb-caption"><span className="signal-dot"/>{analyzing ? 'Comparing evidence' : report ? 'Analysis complete' : 'Evidence engine'}</div>
  </div>
}
