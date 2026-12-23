import { NavLink, Route, Routes } from 'react-router'

import { OffersPage, type ListVariant } from './offers/OffersPage.tsx'
import { ProfilePage } from './profile/ProfilePage.tsx'
import { SyncPage } from './sync/SyncPage.tsx'

const SAVED_VARIANT: ListVariant = {
  heading: 'Saved',
  fixed: { status: ['saved', 'applied'], include_inactive: true },
  hidden: ['status', 'include_inactive'],
  emptyText: 'No saved offers yet.',
  showSyncLink: false,
}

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
        <Route path="/" element={<OffersPage key="offers" />} />
        <Route path="/saved" element={<OffersPage key="saved" variant={SAVED_VARIANT} />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/sync" element={<SyncPage />} />
        <Route path="*" element={<p>Page not found.</p>} />
      </Routes>
    </div>
  )
}
