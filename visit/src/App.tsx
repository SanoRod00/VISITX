import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Toaster } from 'sonner';
import { AlertOverlay } from './components/AlertOverlay';
import { AnnouncerProvider } from './state/announcer';
import { SettingsProvider, useSettings } from './state/settings';
import { TourProvider, useTour } from './state/tour';
import { EndScreen } from './screens/EndScreen';
import { FormatScreen } from './screens/FormatScreen';
import { JoinScreen } from './screens/JoinScreen';
import { KnowBeforeScreen } from './screens/KnowBeforeScreen';
import { ReadyScreen } from './screens/ReadyScreen';
import { ReplyScreen } from './screens/ReplyScreen';
import { SettingsScreen } from './screens/SettingsScreen';
import { TourScreen } from './screens/TourScreen';

function Toasts() {
  const { calm } = useSettings();
  const { alert } = useTour();
  // Nothing may sit on top of an emergency alert.
  if (alert) return null;
  // Sonner announces its toasts to screen readers itself, so screens don't announce them twice.
  // Top centre, below the tour's top bar (Leave, Settings). In rem, so it moves down with
  // larger text. Every screen keeps its main action at the bottom, so nothing needed is covered.
  return (
    <Toaster
      position="top-center"
      offset={{ top: '7rem' }}
      mobileOffset={{ top: '7rem' }}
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
          <BrowserRouter>
            <Routes>
              <Route path="/" element={<JoinScreen />} />
              <Route path="/format" element={<FormatScreen />} />
              <Route path="/ready" element={<ReadyScreen />} />
              <Route path="/before" element={<KnowBeforeScreen />} />
              <Route path="/tour" element={<TourScreen />} />
              <Route path="/reply" element={<ReplyScreen />} />
              <Route path="/settings" element={<SettingsScreen />} />
              <Route path="/end" element={<EndScreen />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            <AlertOverlay />
            <Toasts />
          </BrowserRouter>
        </TourProvider>
      </AnnouncerProvider>
    </SettingsProvider>
  );
}
