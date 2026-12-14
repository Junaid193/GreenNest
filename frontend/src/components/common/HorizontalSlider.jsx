import { useCallback, useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

export default function HorizontalSlider({
  children,
  className = '',
  itemClassName = '',
  label = 'Carousel',
}) {
  const trackRef = useRef(null);
  const dragRef = useRef({ active: false, startX: 0, startScroll: 0 });
  const [canScrollLeft, setCanScrollLeft] = useState(false);
  const [canScrollRight, setCanScrollRight] = useState(false);
  const [hasOverflow, setHasOverflow] = useState(false);

  const updateControls = useCallback(() => {
    const track = trackRef.current;
    if (!track) return;
    setCanScrollLeft(track.scrollLeft > 1);
    setCanScrollRight(track.scrollLeft + track.clientWidth < track.scrollWidth - 1);
    setHasOverflow(track.scrollWidth > track.clientWidth + 1);
  }, []);

  useEffect(() => {
    updateControls();
    const track = trackRef.current;
    if (!track) return undefined;

    const observer = new ResizeObserver(updateControls);
    observer.observe(track);
    Array.from(track.children).forEach((child) => observer.observe(child));
    return () => observer.disconnect();
  }, [updateControls, children]);

  const onPointerDown = (event) => {
    if (event.pointerType !== 'mouse' || event.button !== 0) return;
    const track = trackRef.current;
    if (!track) return;
    dragRef.current = { active: true, startX: event.clientX, startScroll: track.scrollLeft };
  };

  const onPointerMove = (event) => {
    const track = trackRef.current;
    if (!track || !dragRef.current.active) return;
    const delta = event.clientX - dragRef.current.startX;
    if (Math.abs(delta) > 3) {
      track.style.scrollBehavior = 'auto';
      track.scrollLeft = dragRef.current.startScroll - delta;
    }
  };

  const endDrag = () => {
    const track = trackRef.current;
    if (track) track.style.scrollBehavior = '';
    dragRef.current.active = false;
  };

  const slide = (direction) => {
    const track = trackRef.current;
    if (!track) return;
    const firstItem = track.firstElementChild;
    const step = firstItem ? firstItem.getBoundingClientRect().width : track.clientWidth;
    track.scrollBy({
      left: direction * Math.max(step, track.clientWidth * 0.75),
      behavior: 'smooth',
    });
  };

  const arrowClass =
    'absolute top-1/2 z-10 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-full border border-[#252B23]/10 bg-white/95 text-[#252B23] shadow-[0_4px_14px_rgba(18,61,37,0.12)] transition hover:bg-[#F5F0E5] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20 disabled:cursor-not-allowed disabled:opacity-40';

  return (
    <div className={`relative ${className}`}>
      {hasOverflow && (
        <>
          <button
            type="button"
            onClick={() => slide(-1)}
            disabled={!canScrollLeft}
            aria-label={`Scroll ${label} left`}
            className={`${arrowClass} left-0`}
          >
            <ChevronLeft className="h-5 w-5" />
          </button>
          <button
            type="button"
            onClick={() => slide(1)}
            disabled={!canScrollRight}
            aria-label={`Scroll ${label} right`}
            className={`${arrowClass} right-0`}
          >
            <ChevronRight className="h-5 w-5" />
          </button>
        </>
      )}
      <div
        ref={trackRef}
        onScroll={updateControls}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={endDrag}
        onPointerLeave={endDrag}
        onPointerCancel={endDrag}
        tabIndex={0}
        role="region"
        aria-label={label}
        className="flex snap-x snap-mandatory gap-4 overflow-x-auto pb-2 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {Array.isArray(children)
          ? children.map((child, index) => (
              <div key={child?.key ?? index} className={`snap-start ${itemClassName}`}>
                {child}
              </div>
            ))
          : children}
      </div>
    </div>
  );
}
