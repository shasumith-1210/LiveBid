import React from 'react';
import { Link } from 'react-router-dom';

function Status({ title, text }) {
 return <div className="empty"><h3>{title}</h3><p>{text}</p><Link className="btn dark" to="/">Back to marketplace</Link></div>;
}
export const Unauthorized = () => <Status title="Not allowed" text="Your account does not have access to this page." />;
export const NotFound = () => <Status title="Page not found" text="Check the address and try again." />;
