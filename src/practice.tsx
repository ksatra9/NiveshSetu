import { createRoot } from 'react-dom/client';
import '@fontsource-variable/inter';
import '@fontsource-variable/noto-sans-devanagari';
import { App } from './App.tsx';
import './style.css';
import './tailwind.css';

const path = window.location.pathname.replace(/\/+$/, '');
createRoot(document.getElementById('root')!).render(<App presenter={path === '/presenter'} />);
