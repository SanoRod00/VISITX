import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource-variable/inter';
import '@fontsource-variable/fraunces/opsz.css';
// The real app's tokens and v3 pieces, so the prototype matches the shipped tabs exactly.
import '../../index.css';
import '../../phone.css';
import './v3b.css';
import { Harness } from './App.tsx';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Harness />
  </StrictMode>,
);
