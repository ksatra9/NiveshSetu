import { createRoot } from 'react-dom/client';
import '@fontsource-variable/inter';
import '@fontsource-variable/noto-sans-devanagari';
import { App } from './App.tsx';
import { Pitch } from './Pitch.tsx';
import './style.css';

const path = window.location.pathname.replace(/\/+$/, '');
createRoot(document.getElementById('root')!).render(import.meta.env.DEV && path === '/pitch' ? <Pitch /> : <App presenter={path === '/presenter'} />);
