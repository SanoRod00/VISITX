import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Toaster } from 'sonner';
import { AlertOverlay } from './components/AlertOverlay';
import { TabLayout } from './components/TabLayout';
import { AnnouncerProvider } from './state/announcer';
import { PlayerProvider } from './state/player';
import { SettingsProvider, useSettings } from './state/settings';
import { TourProvider, useTour } from './state/tour';
import { EndScreen } from './screens/EndScreen';
import { ExploreScreen } from './screens/ExploreScreen';
import { FormatScreen } from './screens/FormatScreen';
import { JoinScreen } from './screens/JoinScreen';
import { KnowBeforeScreen } from './screens/KnowBeforeScreen';
import { ReadyScreen } from './screens/ReadyScreen';
import { ReplyScreen } from './screens/ReplyScreen';
import { SettingsScreen } from './screens/SettingsScreen';
import { TourHomeScreen } from './screens/TourHomeScreen';
import { TourScreen } from './screens/TourScreen';
import { PreviewSheet } from './screens/tour/PreviewSheet';

function Toasts() {
  const { calm } = useSettings();
  const { alert } = useTour();
  // Nothing may sit on top of an emergency alert.
  if (alert) return null;
  // Sonner announces its toasts to screen readers itself, so screens don't announce them twice.
  // Top centre, clear of the phone's notch: the tabs and the "Now on tour" bar are at the bottom,
  // so nothing needed is covered.
  return (
    <Toaster
      position="top-center"
      offset={{ top: 'calc(1rem + env(safe-area-inset-top))' }}
      mobileOffset={{ top: 'calc(1rem + env(safe-area-inset-top))' }}
      richColors
      closeButton
      duration={calm ? 6000 : 4000}
    />
  );
}

export default function App() {
  return (
    <SettingsProvider>
      <AnnouncerProvider>
        <TourProvider>
          <PlayerProvider>
            <BrowserRouter>
              <Routes>
                <Route path="/" element={<JoinScreen />} />
                <Route path="/format" element={<FormatScreen />} />
                <Route path="/ready" element={<ReadyScreen />} />
                <Route path="/before" element={<KnowBeforeScreen />} />
                {/* Phone v3: four tabs over one dock; the full stop and previews are sheets on Tour. */}
                <Route element={<TabLayout />}>
                  <Route path="/tour" element={<TourHomeScreen />}>
                    <Route path="stop" element={<TourScreen />} />
                    <Route path="preview/:position" element={<PreviewSheet />} />
                  </Route>
                  <Route path="/explore" element={<ExploreScreen />} />
                  <Route path="/reply" element={<ReplyScreen />} />
                  <Route path="/settings" element={<SettingsScreen />} />
                </Route>
                <Route path="/end" element={<EndScreen />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
              <AlertOverlay />
              <Toasts />
            </BrowserRouter>
          </PlayerProvider>
        </TourProvider>
      </AnnouncerProvider>
    </SettingsProvider>
  );
}
