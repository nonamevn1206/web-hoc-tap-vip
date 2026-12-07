import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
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
