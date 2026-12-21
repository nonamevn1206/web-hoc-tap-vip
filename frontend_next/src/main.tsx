import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import { AppErrorBoundary } from './components/AppErrorBoundary';
import { installGlobalChunkErrorHandlers } from './lib/chunkRecovery';
import { installLiquidSpecular, installScrollReveal } from './lib/liquidSpecular';
import './index.css';
import './styles/tahoe-glass.css';

installGlobalChunkErrorHandlers();
installLiquidSpecular();
installScrollReveal();

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <AppErrorBoundary scope="root">
      <App />
    </AppErrorBoundary>
  </React.StrictMode>
);

if (typeof window !== 'undefined') {
  const win = window as unknown as {
    __ZOPA_APP_READY__?: boolean;
    OmniAndroidBridge?: { onAppReady?: () => void };
  };
  win.__ZOPA_APP_READY__ = true;
  win.OmniAndroidBridge?.onAppReady?.();
}
