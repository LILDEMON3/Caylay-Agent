// A small axonometric engraving. The same projection keeps the routing grid,
// pedestals, and individual profile markers aligned at every viewport width.
function Marker({ x, y, primary = false }: { x: number; y: number; primary?: boolean }) {
  return (
    <g transform={`translate(${x} ${y})`} stroke="#1717eb" strokeLinejoin="round">
      <path d="M-31 9 0-7 31 9 0 25Z" fill="url(#hatch)" stroke="none" />
      <path d="M-29 0V7L0 22 29 7V0" fill="#aaaaff" />
      <path d="M0 15V22L29 7V0Z" fill="#3939f0" />
      <path d="M-29 0 0-15 29 0 0 15Z" fill="white" />
      <ellipse cy="1" rx="16" ry="7.5" fill="url(#hatch)" />
      <g fill={primary ? '#1c1cf1' : '#e8e8ff'} strokeWidth="1.4">
        <path d="M-12 0v-4a12 12 0 0 1 24 0v4q-12 9-24 0Z" />
        <circle cy="-23" r="8" />
      </g>
      <path
        d="M1-15q11 3 11 15L2 4Q7-6 1-15M1-30a8 8 0 0 1 1 14q6-6-1-14"
        fill="url(#hatch)"
        stroke="none"
      />
    </g>
  )
}
export function Illustration() {
  return (
    <svg className="art" viewBox="0 0 420 205" fill="none" aria-hidden="true">
      <defs>
        <pattern
          id="hatch"
          width="3"
          height="3"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(30)"
        >
          <path d="M1 0v3" stroke="#1616ff" />
        </pattern>
        <pattern id="grid" width="40" height="20" patternUnits="userSpaceOnUse">
          <path d="m0 0 40 20m0-20L0 20" stroke="#3737ff" strokeOpacity=".18" strokeWidth=".7" />
          <circle r="1.5" fill="blue" />
        </pattern>
        <radialGradient id="shade">
          <stop offset=".45" stopColor="white" />
          <stop offset="1" stopColor="white" stopOpacity="0" />
        </radialGradient>
        <mask id="cut">
          <ellipse cx="210" cy="117" rx="210" ry="90" fill="url(#shade)" />
        </mask>
      </defs>
      <path mask="url(#cut)" fill="url(#grid)" d="M0 26h420v180H0z" />
      <g stroke="#2929ff">
        <path d="M62 112 210 38l148 74-148 74z" strokeDasharray="2 4" opacity=".55" />
        <path d="m110 116 100-50 100 50M210 55v104" strokeWidth="2" />
        <path d="M210 66v-20" strokeWidth="4" />
        <path d="m210 63 6 3-6 3-6-3Z" fill="blue" />
        <path
          d="M70 72h10m-5-5v10m270-15h10m-5-5v10M135 156h8m-4-4v8m145 1h8m-4-4v8M155 33h6m-3-3v6m102 3h6m-3-3v6"
          strokeWidth="1.4"
        />
      </g>
      <Marker x={210} y={43} primary />
      <Marker x={110} y={116} />
      <Marker x={310} y={116} />
      <Marker x={210} y={157} />
    </svg>
  )
}
