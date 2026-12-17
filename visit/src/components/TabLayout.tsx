import { useEffect, useRef } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { useTour } from '../state/tour';
import { ConnectionStrip } from './ConnectionStrip';
import { NowBar } from './NowBar';
import { TabBar } from './TabBar';

// Tour, Explore, Ask guide and Settings: the page scrolls, and the dock (connection line,
// "Now on tour" bar, tabs) stays at the bottom. Before a tour starts there is no dock.
export function TabLayout() {
  const { started } = useTour();
  const dockRef = useRef<HTMLDivElement>(null);
  const tab = useLocation().pathname.split('/')[1];

  // A new tab starts at its top. A sheet over the Tour tab (/tour/stop) keeps the tab where it was.
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [tab]);

  // The dock's height (it grows with the strip and with large text) becomes the page's end padding.
  useEffect(() => {
    const dock = dockRef.current;
    const root = document.documentElement;
    if (!dock) return;
    const measure = () => root.style.setProperty('--dock-h', `${Math.ceil(dock.getBoundingClientRect().height)}px`);
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(dock);
    return () => {
      watch.disconnect();
      root.style.removeProperty('--dock-h');
    };
  }, [started]);

  return (
    <div className={started ? 'tabs-app' : 'tabs-app is-solo'}>
      <div className="tabs-page">
        <Outlet />
      </div>
      {started && (
        <div className="dock" ref={dockRef}>
          <ConnectionStrip />
          <NowBar />
          <TabBar />
        </div>
      )}
    </div>
  );
}
