import { Compass, MessageCircle, Route, Settings, type LucideIcon } from 'lucide-react';
import { NavLink } from 'react-router-dom';

const TABS: { to: string; label: string; icon: LucideIcon }[] = [
  { to: '/tour', label: 'Tour', icon: Route },
  { to: '/explore', label: 'Explore', icon: Compass },
  { to: '/reply', label: 'Ask guide', icon: MessageCircle },
  { to: '/settings', label: 'Settings', icon: Settings },
];

// The bottom tabs: an icon and a word each, 56 px tall, above the phone's home bar.
// NavLink marks the open tab with aria-current="page".
export function TabBar() {
  return (
    <nav className="tabbar" aria-label="Main">
      <ul>
        {TABS.map((t) => {
          const Icon = t.icon;
          return (
            <li key={t.to}>
              <NavLink to={t.to} className="tabbar-tab">
                <span className="tabbar-icon" aria-hidden="true">
                  <Icon size={22} strokeWidth={2.1} />
                </span>
                <span className="tabbar-label">{t.label}</span>
              </NavLink>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
