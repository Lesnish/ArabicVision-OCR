import React from "react";

export function Seal() {
  return (
    <svg
      className="seal"
      viewBox="-25 -25 50 50"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.45"
      aria-hidden="true"
    >
      {Array.from({ length: 8 }, (_, i) => (
        <path
          key={i}
          transform={"rotate(" + 45 * i + ")"}
          d="M0 -23 L7 -13 L0 -5 L-7 -13 Z M0 -5 L5 -5 L5 0"
        />
      ))}
      <circle r="2" fill="currentColor" stroke="none" />
    </svg>
  );
}
export function Brand() {
  return (
    <div className="brand">
      <Seal />
      Arabic<span>Vision</span>
    </div>
  );
}
