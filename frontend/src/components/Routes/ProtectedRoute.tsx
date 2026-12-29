import { Navigate, Outlet } from "react-router";
import AssistantLauncher from "../../features/knowledgeAssistant/AssistantLauncher";
import { useAuth } from "../../hooks/useAuth";

function ProtectedRoute() {
    const { user, loading } = useAuth();

    if (loading) {
        return <p>Loading...</p>;
    }

    if (!user) {
        return <Navigate to="/login" replace />;
    }

    return <><Outlet /><AssistantLauncher key={user.userId}/></>;
}

export default ProtectedRoute;