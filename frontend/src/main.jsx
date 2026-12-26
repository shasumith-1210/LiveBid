import React from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import { AuthProvider } from './auth/AuthContext';
import { MarketProvider } from './state/MarketContext';
import './styles.css';

createRoot(document.getElementById('root')).render(<BrowserRouter><AuthProvider><MarketProvider><App /></MarketProvider></AuthProvider></BrowserRouter>);
