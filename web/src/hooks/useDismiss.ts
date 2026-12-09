import { useEffect, type RefObject } from "react";

/** Closes a popover or menu on Escape or on a click outside it (and outside the button that opened it). */
export function useDismiss(open: boolean, refs: RefObject<HTMLElement>[], onClose: () => void) {
  useEffect(() => {
    if (!open) return;
    const onDown = (event: MouseEvent) => {
      if (!refs.some((ref) => ref.current?.contains(event.target as Node))) onClose();
    };
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open, refs, onClose]);
}
