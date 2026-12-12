import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Toaster } from 'sonner';
import { AlertOverlay } from './components/AlertOverlay';
import { AnnouncerProvider } from './state/announcer';
import { SettingsProvider, useSettings } from './state/settings';
import { TourProvider } from './state/tour';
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
  // Sonner announces its toasts to screen readers itself, so screens don't announce them twice.
  return <Toaster position="bottom-center" richColors closeButton duration={calm ? 6000 : 4000} />;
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
