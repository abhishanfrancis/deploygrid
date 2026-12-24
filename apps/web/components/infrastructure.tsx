import { ShieldCheck } from "lucide-react";
import {
  siGithub,
  siDocker,
  siKubernetes,
  type SimpleIcon,
} from "simple-icons";

export function BrandIcon({ icon }: { icon: SimpleIcon }) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden
      width="1em"
      height="1em"
      fill="currentColor"
    >
      <path d={icon.path} />
    </svg>
  );
}

function Satellite({
  x,
  y,
  icon,
}: {
  x: number;
  y: number;
  icon?: SimpleIcon;
}) {
  return (
    <g transform={`translate(${x},${y})`}>
      <use
        href="#tile"
        transform="translate(0 26) scale(.29)"
        fill="#071836"
        stroke="#1d4da5"
        strokeWidth="3"
      />
      <use
        href="#tile"
        transform="translate(0 19) scale(.32)"
        fill="#061633"
        stroke="#285aac"
        strokeWidth="3"
      />
      <use
        href="#tile"
        transform="translate(0 15) scale(.3)"
        fill="url(#edge)"
        stroke="#3283ff"
        strokeWidth="3"
      />
      <use
        href="#tile"
        transform="translate(0 7) scale(.3)"
        fill="url(#edge)"
        stroke="#376fc1"
        strokeWidth="3"
      />
      <use
        href="#tile"
        transform="scale(.3)"
        fill="url(#face)"
        stroke="#77acff"
        strokeWidth="4"
      />
      <g
        transform="matrix(1 .53 -1 .53 0 0)"
        color={icon?.slug === "docker" ? "#72c2ff" : "#e3f2ff"}
      >
        {icon ? (
          <path
            d={icon.path}
            transform="scale(1.64) translate(-12 -12)"
            fill="currentColor"
          />
        ) : (
          <ShieldCheck x="-20" y="-20" size="40" />
        )}
      </g>
    </g>
  );
}

function Chip({ y, top = false }: { y: number; top?: boolean }) {
  return (
    <g transform={`translate(336 ${y})`}>
      <use
        href="#tile"
        y="29"
        fill="#0c2b8a"
        stroke="#005eff"
        strokeWidth="6"
        filter="url(#haze)"
      />
      <use
        href="#tile"
        y="27"
        fill="#072679"
        stroke="#548fff"
        strokeWidth="1.5"
      />
      <use
        href="#tile"
        y="22"
        fill="none"
        stroke="#88edff"
        strokeWidth="3"
        filter="url(#glow)"
      />
      <use href="#tile" y="22" fill="none" stroke="#9adfff" strokeWidth="2" />
      <path
        d="M-170 0H170V20Q170 26 160 31L10 112Q0 117 -10 112L-160 31Q-170 26 -170 20Z"
        fill="url(#edge)"
        stroke="#5e9aff"
      />
      {Array.from({ length: 23 }, (_, i) => (
        <g key={i}>
          <path
            d={`M${i * 5 + 30} ${-i * 2.7 + 79}v9`}
            stroke="#90dbff"
            opacity=".45"
          />
          <circle
            cx={-148 + i * 6}
            cy={25 + i * 3.24}
            r="1.2"
            fill={i < 3 ? "#fff" : "#81bdff"}
          />
        </g>
      ))}
      <use
        href="#tile"
        fill={top ? "url(#surface)" : "url(#glass)"}
        stroke="#83c4ff"
        strokeWidth="1.6"
      />
      <use href="#tile" fill="url(#dots)" transform="scale(.96)" />
      <use
        href="#tile"
        fill="none"
        transform="scale(.931)"
        stroke="#89c6ff"
        strokeWidth="1"
        opacity=".68"
      />
      {top && (
        <>
          <path
            d="M-170 -1q0 6 10 11L-10 91q10 5 20 0L160 10q10-5 10-11"
            fill="none"
            stroke="#e1f8ff"
            strokeWidth="2"
            filter="url(#glow)"
          />
          <g transform="matrix(1 .54 -1 .54 0 -8)">
            <path
              id="cloud"
              d="M-28 30a26 26 0 0 1-3-52A35 35 0 0 1 35 -8a19 19 0 0 1-1 38Z"
            />
            <use
              href="#cloud"
              fill="#163ed6"
              transform="translate(9,9)"
              filter="url(#glow)"
            />
            <use href="#cloud" fill="#a8cbff" transform="translate(4,4)" />
            <use href="#cloud" fill="white" />
            <path
              d="M-13 2 0-11 13 2M0-10v28"
              fill="none"
              stroke="#367aff"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="7"
            />
          </g>
        </>
      )}
    </g>
  );
}

export function Infrastructure() {
  const paths = [
    "M76 187l67 36q8 5 16 0l92-50",
    "M561 119l-125 68",
    "M579 308l-60 32q-8 4-16 0l-93-50",
    "M149 391l66-36q8-4 0-9l-38-20q-8-4 0-9l46-25",
  ];
  return (
    <svg
      className="system"
      viewBox="0 0 660 500"
      role="img"
      aria-label="GitHub, Docker, security checks and Kubernetes connected to a cloud stack"
    >
      <defs>
        <pattern
          id="mesh"
          width="80"
          height="43.2"
          patternUnits="userSpaceOnUse"
        >
          <path
            d="M0 21.6 40 0 80 21.6 40 43.2Z"
            stroke="#235291"
            strokeWidth=".72"
            fill="none"
          />
          <circle cx="40" cy="0" r="1.7" fill="#4589dc" />
        </pattern>
        <pattern
          id="dots"
          width="28"
          height="15.12"
          patternUnits="userSpaceOnUse"
        >
          <path
            d="M0 7.56 14 0 28 7.56 14 15.12Z"
            stroke="#bfe9ff"
            opacity=".15"
            strokeWidth=".7"
            fill="none"
          />
        </pattern>
        <filter id="haze" x="-60%" y="-80%" width="220%" height="260%">
          <feGaussianBlur stdDeviation="18" />
        </filter>
        <filter id="glow" x="-100%" y="-100%" width="300%" height="300%">
          <feGaussianBlur stdDeviation="3" />
        </filter>
        <radialGradient id="fade">
          <stop stopColor="white" />
          <stop offset=".6" stopColor="white" stopOpacity=".8" />
          <stop offset="1" stopColor="white" stopOpacity="0" />
        </radialGradient>
        <mask id="rim">
          <ellipse cx="330" cy="250" rx="382" ry="253" fill="url(#fade)" />
        </mask>
        <linearGradient id="edge">
          <stop stopColor="#2774ff" />
          <stop offset=".08" stopColor="#0b39a3" />
          <stop offset=".44" stopColor="#3375ed" />
          <stop offset=".49" stopColor="#6db5ff" />
          <stop offset=".52" stopColor="#1547cd" />
          <stop offset=".87" stopColor="#081e72" />
          <stop offset="1" stopColor="#2775ff" />
        </linearGradient>
        <linearGradient id="surface" x1="0" y1="0" x2=".8" y2="1">
          <stop stopColor="#64c6ff" />
          <stop offset=".49" stopColor="#307fff" />
          <stop offset="1" stopColor="#1943f9" />
        </linearGradient>
        <linearGradient id="glass" x1="0" y1="0" x2="0" y2="1">
          <stop stopColor="#174adc" />
          <stop offset=".7" stopColor="#021453" />
          <stop offset="1" stopColor="#116bff" />
        </linearGradient>
        <linearGradient id="face" x1="0" y1="0" x2=".85" y2="1">
          <stop stopColor="#2261c7" />
          <stop offset="1" stopColor="#081b49" />
        </linearGradient>
        <path
          id="tile"
          d="M-160 -10Q-180 0-160 10L-10 91Q0 96 10 91L160 10Q180 0 160-10L10-91Q0-96-10-91Z"
        />
      </defs>
      <g mask="url(#rim)">
        <path d="M0 0h660v500H0z" fill="url(#mesh)" />
        <path
          d="M0 432 507 158l-213-115M95 443l236-128L0 136M620 13 0 348M380 500l285-154M660 389 0 32M0 229l504 271M93 0l567 306"
          fill="none"
          stroke="#4188ff"
          strokeWidth="1.4"
          strokeDasharray="4 5"
          opacity=".72"
        />
      </g>
      {paths.map((d) => (
        <g key={d} fill="none">
          <path d={d} stroke="#1586ff" strokeWidth="7" filter="url(#glow)" />
          <path d={d} stroke="#65c1ff" strokeWidth="1.8" />
        </g>
      ))}
      {[
        [150, 225],
        [473, 167],
        [514, 342],
        [204, 361],
        [317, 415],
        [96, 296],
        [405, 72],
        [585, 211],
      ].map(([x, y]) => (
        <g key={x} transform={`translate(${x} ${y})`}>
          <circle r="8" fill="#026aff" filter="url(#glow)" />
          <circle r="3.5" fill="#b5eeff" />
        </g>
      ))}
      <Satellite x={76} y={161} icon={siGithub} />
      <Satellite x={561} y={98} icon={siDocker} />
      <Chip y={291} />
      <Chip y={235} />
      <Chip y={179} top />
      <Satellite x={579} y={284} icon={siKubernetes} />
      <Satellite x={149} y={371} />
    </svg>
  );
}
