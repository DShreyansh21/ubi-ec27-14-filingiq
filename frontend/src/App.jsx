import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import { Empty, Loading } from "./components/States";
import Assistant from "./pages/Assistant";
import Company from "./pages/Company";
import Dashboard from "./pages/Dashboard";
import DataQuality from "./pages/DataQuality";
import Definitions from "./pages/Definitions";
import Login from "./pages/Login";
import NewNote from "./pages/NewNote";
import NoteDetail from "./pages/NoteDetail";
import Notes from "./pages/Notes";

export default function App() {
  const { user, checking } = useAuth();
  if (checking) return <Loading label="Checking your session" />;
  if (!user) return <Login />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="companies/:cik" element={<Company />} />
        <Route path="assistant" element={<Assistant />} />
        <Route path="notes" element={<Notes key="all" />} />
        <Route path="notes/new" element={<NewNote />} />
        <Route path="notes/:id" element={<NoteDetail />} />
        <Route
          path="approvals"
          element={user.role === "approver" ? <Notes key="approvals" approvals /> : <Navigate to="/notes" replace />}
        />
        <Route path="data-quality" element={<DataQuality />} />
        <Route path="definitions" element={<Definitions />} />
        <Route path="*" element={<Empty title="Page not found">Use the menu to continue.</Empty>} />
      </Route>
    </Routes>
  );
}
