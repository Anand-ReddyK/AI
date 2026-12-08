import React from "react";

const GRATICULE_X = [160, 320, 480, 640, 800, 960, 1120, 1280, 1440];
const GRATICULE_Y = [120, 240, 360, 480, 600, 720, 840];

// Main western continent + eastern island + southern shelf vector paths
const WESTERN_LAND_PATH =
  "M -20 90 L 210 75 L 340 135 L 430 118 L 545 190 L 510 275 L 595 335 L 560 440 L 470 505 L 495 615 L 405 695 L 430 820 L 320 980 L -20 980 Z";

const EASTERN_ISLAND_PATH =
  "M 1110 155 L 1245 130 L 1385 185 L 1475 150 L 1620 215 L 1620 640 L 1465 605 L 1365 655 L 1250 580 L 1215 470 L 1115 415 L 1065 285 Z";

const VERIFIED_TERRITORY_PATH =
  "M 1095 168 L 1242 142 L 1378 196 L 1465 165 L 1545 228 L 1515 392 L 1385 452 L 1245 430 L 1125 365 L 1078 278 Z";

const NORTHERN_SHOAL_PATH =
  "M 695 85 L 845 72 L 925 125 L 875 185 L 745 170 L 680 132 Z";

export default function CartographicBackdrop({ variant = "hero" }) {
  const isHero = variant === "hero";
  const territoryOpacity = isHero ? 0.78 : 0.48;
  const lineOpacity = isHero ? 1 : 0.88;

  return (
    <div
      className="fixed inset-0 w-full h-full pointer-events-none select-none overflow-hidden z-0 bg-background"
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 1600 960"
        preserveAspectRatio="xMidYMid slice"
        className="w-full h-full block"
      >
        <defs>
          {/* Fine 45° engraved land-hatch */}
          <pattern
            id="map-land-hatch"
            width="16"
            height="16"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <line
              x1="0"
              y1="0"
              x2="0"
              y2="16"
              stroke="rgba(29, 28, 32, 0.09)"
              strokeWidth="1"
            />
          </pattern>

          {/* Denser 45° / -45° cross-hatch for featured territory */}
          <pattern
            id="map-cross-hatch"
            width="11"
            height="11"
            patternUnits="userSpaceOnUse"
          >
            <path
              d="M 0 11 L 11 0 M -2.75 2.75 L 2.75 -2.75 M 8.25 13.75 L 13.75 8.25"
              stroke="rgba(29, 28, 32, 0.16)"
              strokeWidth="0.95"
            />
            <path
              d="M 0 0 L 11 11 M -2.75 8.25 L 2.75 13.75 M 8.25 -2.75 L 13.75 2.75"
              stroke="rgba(29, 28, 32, 0.13)"
              strokeWidth="0.95"
            />
          </pattern>
        </defs>

        {/* Base paper board */}
        <rect x="0" y="0" width="1600" height="960" fill="#EFEBE3" />

        {/* 10° Dashed Graticule Grid */}
        <g stroke="rgba(29, 28, 32, 0.13)" strokeWidth="1" strokeDasharray="6 5">
          {GRATICULE_X.map((x) => (
            <line key={`gx-${x}`} x1={x} y1="0" x2={x} y2="960" />
          ))}
          {GRATICULE_Y.map((y) => (
            <line key={`gy-${y}`} x1="0" y1={y} x2="1600" y2={y} />
          ))}
        </g>

        {/* + Crosshairs at Graticule Intersections */}
        <g stroke="rgba(29, 28, 32, 0.24)" strokeWidth="1.1">
          {GRATICULE_X.map((x) =>
            GRATICULE_Y.map((y) => (
              <g key={`cross-${x}-${y}`}>
                <line x1={x - 4} y1={y} x2={x + 4} y2={y} />
                <line x1={x} y1={y - 4} x2={x} y2={y + 4} />
              </g>
            ))
          )}
        </g>

        {/* 4 Stepped Concentric Coast-Parallel Contour Rings */}
        <g fill="none" stroke="#1D1C20" strokeLinejoin="round" opacity={lineOpacity}>
          {/* Western Coast Contours */}
          <path d={WESTERN_LAND_PATH} strokeWidth="10" strokeOpacity="0.1" transform="translate(8, 2)" />
          <path d={WESTERN_LAND_PATH} strokeWidth="22" strokeOpacity="0.065" transform="translate(16, 4)" />
          <path d={WESTERN_LAND_PATH} strokeWidth="36" strokeOpacity="0.045" transform="translate(26, 6)" />
          <path d={WESTERN_LAND_PATH} strokeWidth="52" strokeOpacity="0.03" transform="translate(38, 8)" />

          {/* Eastern Island Contours */}
          <path d={EASTERN_ISLAND_PATH} strokeWidth="10" strokeOpacity="0.1" />
          <path d={EASTERN_ISLAND_PATH} strokeWidth="22" strokeOpacity="0.065" />
          <path d={EASTERN_ISLAND_PATH} strokeWidth="36" strokeOpacity="0.045" />
          <path d={EASTERN_ISLAND_PATH} strokeWidth="52" strokeOpacity="0.03" />
        </g>

        {/* Engraved Landmasses with 45° Hatch */}
        <g opacity={lineOpacity}>
          <path
            d={WESTERN_LAND_PATH}
            fill="url(#map-land-hatch)"
            stroke="#1D1C20"
            strokeWidth="2.2"
            strokeOpacity="0.45"
            strokeLinejoin="round"
          />
          <path
            d={EASTERN_ISLAND_PATH}
            fill="url(#map-land-hatch)"
            stroke="#1D1C20"
            strokeWidth="2.2"
            strokeOpacity="0.45"
            strokeLinejoin="round"
          />
          <path
            d={NORTHERN_SHOAL_PATH}
            fill="url(#map-land-hatch)"
            stroke="#1D1C20"
            strokeWidth="1.6"
            strokeOpacity="0.36"
            strokeLinejoin="round"
          />
        </g>

        {/* Bold #EDBD2E Painted Territory Polygon + Cross-Hatch */}
        <g opacity={territoryOpacity}>
          <path
            d={VERIFIED_TERRITORY_PATH}
            fill="#EDBD2E"
            stroke="none"
          />
          <path
            d={VERIFIED_TERRITORY_PATH}
            fill="url(#map-cross-hatch)"
            stroke="#1D1C20"
            strokeWidth="1.8"
            strokeOpacity="0.55"
            strokeDasharray="8 5"
            strokeLinejoin="round"
          />
        </g>

        {/* Dashed Route Arc + Ink X Pins */}
        <g opacity={lineOpacity}>
          <path
            d="M 435 455 Q 785 265 1175 305"
            fill="none"
            stroke="#1D1C20"
            strokeWidth="1.8"
            strokeOpacity="0.5"
            strokeDasharray="7 5"
          />
          {/* Origin Pin X */}
          <g transform="translate(435, 455)" stroke="#1D1C20" strokeWidth="2.2" strokeLinecap="round" opacity="0.7">
            <line x1="-6" y1="-6" x2="6" y2="6" />
            <line x1="6" y1="-6" x2="-6" y2="6" />
          </g>
          {/* Destination Pin X */}
          <g transform="translate(1175, 305)" stroke="#1D1C20" strokeWidth="2.2" strokeLinecap="round" opacity="0.7">
            <line x1="-6" y1="-6" x2="6" y2="6" />
            <line x1="6" y1="-6" x2="-6" y2="6" />
          </g>
        </g>

        {/* Spaced-Capital Engraved Cartographic Labels */}
        <g
          fill="#1D1C20"
          opacity={isHero ? 0.56 : 0.42}
          style={{ fontFamily: '"Libre Caslon Text", Georgia, serif' }}
        >
          <text
            x="230"
            y="365"
            fontSize="13"
            fontWeight="700"
            letterSpacing="0.32em"
          >
            POLICY ARCHIVE
          </text>
          <text
            x="1195"
            y="272"
            fontSize="13"
            fontWeight="700"
            letterSpacing="0.28em"
          >
            VERIFIED SECTOR
          </text>
          <text
            x="760"
            y="315"
            fontSize="12"
            fontStyle="italic"
            letterSpacing="0.26em"
          >
            TRUST BOUNDARY
          </text>
          <text
            x="745"
            y="625"
            fontSize="11.5"
            fontStyle="italic"
            letterSpacing="0.34em"
            opacity="0.75"
          >
            AUDIT CHANNEL
          </text>
        </g>

        {/* Minimalist Geometric Compass Rose (Lower Right) */}
        <g transform="translate(1485, 845)" opacity={isHero ? 0.55 : 0.4}>
          <circle
            cx="0"
            cy="0"
            r="34"
            fill="none"
            stroke="#1D1C20"
            strokeWidth="1"
            strokeDasharray="3 3"
          />
          <circle cx="0" cy="0" r="24" fill="none" stroke="#1D1C20" strokeWidth="1" />
          {/* 4-point star */}
          <polygon points="0,-30 5,-5 0,0" fill="#1D1C20" />
          <polygon points="0,-30 -5,-5 0,0" fill="none" stroke="#1D1C20" strokeWidth="1" />
          <polygon points="0,30 5,5 0,0" fill="none" stroke="#1D1C20" strokeWidth="1" />
          <polygon points="0,30 -5,5 0,0" fill="#1D1C20" />
          <polygon points="30,0 5,5 0,0" fill="#1D1C20" />
          <polygon points="30,0 5,-5 0,0" fill="none" stroke="#1D1C20" strokeWidth="1" />
          <polygon points="-30,0 -5,5 0,0" fill="none" stroke="#1D1C20" strokeWidth="1" />
          <polygon points="-30,0 -5,-5 0,0" fill="#1D1C20" />
          <text
            x="0"
            y="-38"
            textAnchor="middle"
            fill="#1D1C20"
            fontSize="10"
            fontWeight="700"
            style={{ fontFamily: '"Libre Caslon Text", Georgia, serif', letterSpacing: "0.14em" }}
          >
            N
          </text>
        </g>
      </svg>
    </div>
  );
}
