/**
 * Twin View page — currently redirects to App which contains the full layout.
 * This will become more complex in later phases with routing.
 */
import React from 'react';
import App from '@/App';

export const TwinView: React.FC = () => {
  return <App />;
};

export default TwinView;
