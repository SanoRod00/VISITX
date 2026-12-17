import { Outlet } from 'react-router-dom';
import { useTour } from '../state/tour';
import { ConnectionStrip } from './ConnectionStrip';
import { NowBar } from './NowBar';
import { TabBar } from './TabBar';

// Tour, Explore, Ask guide and Settings: the page scrolls, and the dock (connection line,
// "Now on tour" bar, tabs) stays at the bottom. Before a tour starts there is no dock.
export function TabLayout() {
  const { started } = useTour();
  return (
    <div className={started ? 'tabs-app' : 'tabs-app is-solo'}>
      <div className="tabs-page">
        <Outlet />
      </div>
      {started && (
        <div className="dock">
          <ConnectionStrip />
          <NowBar />
          <TabBar />
        </div>
      )}
    </div>
  );
}
