import type { SVGProps } from "react";

export type IconName =
  | "sun" | "moon" | "upload" | "send" | "document" | "chat" | "logout"
  | "arrow-left" | "arrow-right" | "plus" | "close" | "sparkle" | "menu" | "check";

export function Icon({ name, size = 20, ...props }: SVGProps<SVGSVGElement> & { name: IconName; size?: number }) {
  const common = { width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, "aria-hidden": true, ...props };

  const paths: Record<IconName, React.ReactNode> = {
    sun: <><circle cx="12" cy="12" r="3.5" /><path d="M12 2v2M12 20v2M4.93 4.93l1.42 1.42M17.65 17.65l1.42 1.42M2 12h2M20 12h2M4.93 19.07l1.42-1.42M17.65 6.35l1.42-1.42" /></>,
    moon: <path d="M20.25 15.2A8.5 8.5 0 018.8 3.75 8.5 8.5 0 1020.25 15.2z" />,
    upload: <><path d="M12 16V4M7.5 8.5L12 4l4.5 4.5" /><path d="M5 14v4.25A1.75 1.75 0 006.75 20h10.5A1.75 1.75 0 0019 18.25V14" /></>,
    send: <><path d="M21 3L10 14" /><path d="M21 3l-7 18-4-7-7-4 18-7z" /></>,
    document: <><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" /><path d="M14 2v6h6M8 13h8M8 17h6" /></>,
    chat: <><path d="M21 15a4 4 0 01-4 4H8l-5 3V7a4 4 0 014-4h10a4 4 0 014 4z" /><path d="M8 10h8M8 14h5" /></>,
    logout: <><path d="M10 4H5a2 2 0 00-2 2v12a2 2 0 002 2h5" /><path d="M14 16l4-4-4-4M18 12H8" /></>,
    "arrow-left": <path d="M19 12H5M11 18l-6-6 6-6" />,
    "arrow-right": <path d="M5 12h14M13 6l6 6-6 6" />,
    plus: <path d="M12 5v14M5 12h14" />,
    close: <path d="M6 6l12 12M18 6L6 18" />,
    sparkle: <><path d="M12 3l1.7 4.3L18 9l-4.3 1.7L12 15l-1.7-4.3L6 9l4.3-1.7L12 3z" /><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15z" /></>,
    menu: <path d="M4 6h16M4 12h16M4 18h16" />,
    check: <path d="M5 12l4 4L19 6" />,
  };

  return <svg {...common}>{paths[name]}</svg>;
}
