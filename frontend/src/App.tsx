import { NavLink, Route, Routes } from 'react-router'

import { OffersPage } from './offers/OffersPage.tsx'

export default function App() {
  return (
    <div className="mx-auto flex min-h-svh max-w-6xl flex-col gap-6 px-6 py-8">
      <header className="flex flex-col gap-3">
        <h1 className="text-3xl font-medium">JobFinder</h1>
        <nav className="flex gap-4">
          <NavLink to="/">Offers</NavLink>
          <NavLink to="/saved">Saved</NavLink>
          <NavLink to="/profile">Profile</NavLink>
          <NavLink to="/sync">Sync</NavLink>
        </nav>
      </header>
      <Routes>
        <Route path="/" element={<OffersPage />} />
        <Route path="/saved" element={<p>Saved offers will appear here.</p>} />
        <Route path="/profile" element={<p>Profile will appear here.</p>} />
        <Route path="/sync" element={<p>Sync will appear here.</p>} />
        <Route path="*" element={<p>Page not found.</p>} />
      </Routes>
    </div>
  )
}
