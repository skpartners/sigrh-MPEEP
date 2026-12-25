import { useEffect, useRef, type PointerEvent } from "react";
import { drawStrokes, INKS, NIBS, type Ink, type InkPoint, type Nib, type Stroke } from "./trace";

/** Feuille tactile : doigt, stylet ou souris. Le trait suit la vitesse, ou la pression du stylet. */
export function PlancheEncre({
  strokes,
  onChange,
  ink,
  nib,
  label,
}: {
  strokes: Stroke[];
  onChange: (strokes: Stroke[]) => void;
  ink: Ink;
  nib: Nib;
  label: string;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const current = useRef<{ id: number; points: InkPoint[]; time: number } | null>(null);
  const paint = useRef<() => void>(() => {});
  const frame = useRef(0);

  useEffect(() => {
    paint.current = () => {
      const node = canvas.current;
      const context = node?.getContext("2d");
      if (!node || !context) return;
      const ratio = window.devicePixelRatio || 1;
      const { clientWidth: width, clientHeight: height } = node;
      if (node.width !== Math.round(width * ratio) || node.height !== Math.round(height * ratio)) {
        node.width = Math.round(width * ratio);
        node.height = Math.round(height * ratio);
      }
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      context.clearRect(0, 0, width, height);
      drawStrokes(context, current.current ? [...strokes, current.current.points] : strokes, width, NIBS[nib], INKS[ink]);
    };
    paint.current();
  }, [strokes, ink, nib]);

  useEffect(() => {
    const node = canvas.current;
    if (!node) return;
    const observer = new ResizeObserver(() => paint.current());
    observer.observe(node);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame.current);
    };
  }, []);

  function add(event: globalThis.PointerEvent, first = false) {
    const node = canvas.current;
    const stroke = current.current;
    if (!node || !stroke) return;
    const box = node.getBoundingClientRect();
    const x = (event.clientX - box.left) / box.width;
    const y = (event.clientY - box.top) / box.width;
    const last = stroke.points[stroke.points.length - 1];
    const distance = last ? Math.hypot(x - last.x, y - last.y) : 0;
    if (!first && distance < 0.0015) return;
    const elapsed = Math.max(1, event.timeStamp - stroke.time);
    const speed = (distance * 600) / elapsed;
    const target =
      event.pointerType === "pen" && event.pressure > 0 ? 0.45 + event.pressure * 1.2 : Math.min(1.25, Math.max(0.62, 1.25 - speed * 0.22));
    stroke.points.push({ x, y, f: last ? last.f * 0.7 + target * 0.3 : event.pointerType === "pen" ? target : 0.9 });
    stroke.time = event.timeStamp;
  }

  function down(event: PointerEvent<HTMLCanvasElement>) {
    if (current.current || event.button !== 0) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    current.current = { id: event.pointerId, points: [], time: event.timeStamp };
    add(event.nativeEvent, true);
    paint.current();
  }

  function move(event: PointerEvent<HTMLCanvasElement>) {
    if (current.current?.id !== event.pointerId) return;
    const merged = event.nativeEvent.getCoalescedEvents?.() ?? [];
    (merged.length ? merged : [event.nativeEvent]).forEach((item) => add(item));
    cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => paint.current());
  }

  function up(event: PointerEvent<HTMLCanvasElement>) {
    const stroke = current.current;
    if (stroke?.id !== event.pointerId) return;
    current.current = null;
    cancelAnimationFrame(frame.current);
    onChange([...strokes, stroke.points]);
  }

  return (
    <canvas
      ref={canvas}
      className="sg-canvas"
      role="img"
      aria-label={label}
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={up}
      onPointerCancel={up}
    />
  );
}
