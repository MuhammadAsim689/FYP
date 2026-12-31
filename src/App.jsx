import { Routes, Route, Navigate } from "react-router-dom";

import Login from "./pages/Login";
import ForgotPassword from "./pages/ForgotPassword";
import ResetPassword from "./pages/ResetPassword";
import ProtectedRoute from "./components/ProtectedRoute";

import AdminDashboard from "./pages/AdminDashboard";
import TeacherDashboard from "./pages/TeacherDashboard";
import StudentDashboard from "./pages/StudentDashboard";

import Students from "./pages/Students";
import Teachers from "./pages/Teachers";
import Courses from "./pages/Courses";
import Prediction from "./pages/Prediction";
import Attendance from "./pages/Attendance";
import Marks from "./pages/Marks";
import Reports from "./pages/Reports";
import Enrollments from "./pages/Enrollments";
import ModelEvaluation from "./pages/ModelEvaluation";
import ModelFeedback from "./pages/ModelFeedback";
import StudentProfile from "./pages/StudentProfile";
import Alerts from "./pages/Alerts";
import Settings from "./pages/Settings";
import AdminPlacements from "./pages/AdminPlacements";
import StudentPlacements from "./pages/StudentPlacements";

function App() {
    return (
        <Routes>
            <Route path="/" element={<Login />} />
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route path="/reset-password" element={<ResetPassword />} />

            <Route
                path="/admin"
                element={
                    <ProtectedRoute path="/admin">
                        <AdminDashboard />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/teacher"
                element={
                    <ProtectedRoute path="/teacher">
                        <TeacherDashboard />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/student"
                element={
                    <ProtectedRoute path="/student">
                        <StudentDashboard />
                    </ProtectedRoute>
                }
            />

            <Route
                path="/students"
                element={
                    <ProtectedRoute path="/students">
                        <Students />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/teachers"
                element={
                    <ProtectedRoute path="/teachers">
                        <Teachers />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/courses"
                element={
                    <ProtectedRoute path="/courses">
                        <Courses />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/admin/enrollments"
                element={
                    <ProtectedRoute path="/admin/enrollments">
                        <Enrollments />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/admin/models"
                element={
                    <ProtectedRoute path="/admin/models">
                        <ModelEvaluation />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/admin/feedback"
                element={
                    <ProtectedRoute path="/admin/feedback">
                        <ModelFeedback />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/admin/placements"
                element={
                    <ProtectedRoute path="/admin/placements">
                        <AdminPlacements />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/student/placements"
                element={
                    <ProtectedRoute path="/student/placements">
                        <StudentPlacements />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/alerts"
                element={
                    <ProtectedRoute path="/alerts">
                        <Alerts />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/profile"
                element={
                    <ProtectedRoute path="/profile">
                        <StudentProfile />
                    </ProtectedRoute>
                }
            />
            {/* Friendly aliases: marks are one shared page (read-only for admin) */}
            <Route path="/admin/marks" element={<Navigate to="/marks" replace />} />
            <Route
                path="/settings"
                element={
                    <ProtectedRoute path="/settings">
                        <Settings />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/prediction"
                element={
                    <ProtectedRoute path="/prediction">
                        <Prediction />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/attendance"
                element={
                    <ProtectedRoute path="/attendance">
                        <Attendance />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/marks"
                element={
                    <ProtectedRoute path="/marks">
                        <Marks />
                    </ProtectedRoute>
                }
            />
            <Route
                path="/reports"
                element={
                    <ProtectedRoute path="/reports">
                        <Reports />
                    </ProtectedRoute>
                }
            />

            <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
    );
}

export default App;
