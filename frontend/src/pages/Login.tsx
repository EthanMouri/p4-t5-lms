import { useState } from "react";
import Input from "../components/Input";
import Button from "../components/Button";
import Logo from "../assets/LMS-2.png";
import "../styles/guest.css";
import { Link, useNavigate } from "react-router";
import { getCurrentUser, login } from "../api/authService";
import { useAuth } from "../hooks/useAuth";
import { isUser } from "../interfaces/User";

function Login() {
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState('');
    const navigate = useNavigate();
    const authContext = useAuth();

    function canSubmit(): boolean | undefined {
        if(!email.trim() || !password.trim()) {
            return false;
        }

        return true;
    }

    async function handleSubmit(e: React.FormEvent<HTMLFormElement>): Promise<void> {
        e.preventDefault();

        try {
            await login({ email, password });

            const user = await getCurrentUser();

            if (!isUser(user.data)) {
                throw new Error("The server returned an invalid user profile.");
            }

            authContext.setUser(user.data);
            navigate("/dashboard");

        } catch (error) {
            setError("Incorrect username or password. Please try again.");
            console.error("Login failed", error);
        }
    }

    return (
        <div className="auth-layout auth-layout--login">
            <div className="auth-aside">
                <h1 className="auth-aside-title">Welcome!</h1>
                <img src={Logo} alt="logo" className="auth-logo" />
                <p className="auth-aside-copy">We're glad to have you back. Sign in to access your classes, track your progress, and continue your learning journey.</p>
                <p className="auth-aside-link">Learn more about LMS <a className="underline" href="https://github.com/ttbr225/p2-t5-lms">Here</a></p>
            </div>
            <form onSubmit={handleSubmit} className="auth-form">
                <div className="auth-form-heading">
                    <h1 className="auth-title">Login</h1>
                    <p className="auth-subtitle">Enter your credentials below.</p>
                </div>
                <div className="auth-fields">
                    <Input label="Email" value={email} onChange={setEmail} type="email" />
                    <Input label="Password" value={password} onChange={setPassword} type="password" />
                    <p className="auth-switch">Don't have an account? <Link className="auth-link" to="/Register">Register</Link></p>
                    <p className="auth-error">{error}</p>
                    <Button label="Login" type="submit" disabled={!canSubmit()} className="guest-button guest-button--primary auth-submit" />
                </div>
            </form>
        </div>
    )
}

export default Login;