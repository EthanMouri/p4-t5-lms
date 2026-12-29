
import { useState } from "react";
import Input from "../components/Input";
import Button from "../components/Button";
import Logo from "../assets/LMS-2.png";
import "../styles/guest.css";
import { Link } from "react-router";
import RadioButton from "../components/RadioButton";
import type { RegisterForm, RegisterErrors } from "../interfaces/Auth";
import { register } from "../api/authService";
import { useNavigate } from "react-router";

function Register() {
    const [email, setEmail] = useState('');
    const [firstName, setFirstName] = useState('');
    const [lastName, setLastName] = useState('');
    const [password, setPassword] = useState('');
    const [verifyPassword, setVerifyPassword] = useState('');
    const [role, setRole] = useState('');
    
    const question = "Which best describes you?";
    const choices = ["Student", "Teacher"];
    const [errors, setErrors] = useState<Partial<RegisterErrors>>({});

    const navigate = useNavigate();

    async function handleSubmit(e: React.SubmitEvent<HTMLFormElement>): Promise<void> {
        e.preventDefault();
        
        const validateErrors = validateForm();
        setErrors(validateErrors);
        if (Object.keys(validateErrors).length > 0) {
            return;
        }

        const user = {
            email: email,
            firstName: firstName,
            lastName: lastName,
            role: role.toUpperCase(),
            password: password,
        } as RegisterForm;

        try {
            await register(user);
            navigate("/login");
        } catch (e) {
            console.error("Registration failed", e);
            setErrors((previous) => ({
                ...previous,
                server: "Registration failed. Check your details and try again.",
            }));
        }

    }

    function canSubmit(): boolean | undefined {
        if(!email.trim() || !firstName.trim() || !lastName.trim() || !password.trim() || !verifyPassword.trim() || !role) {
            return false;
        }
        return true;
    }

    const validateForm = (): Partial<Record<keyof RegisterErrors, string>> => {
        const errors: Partial<Record<keyof RegisterErrors, string>> = {};

        if (!firstName.trim()) {
            errors.firstName = "First name is required";
        }

        if (!lastName.trim()) {
            errors.lastName = "Last name is required";
        }
        if (!email.trim()) {
            errors.email = "Email is required";
        } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
            errors.email = "Invalid email address";
        }
        if (password.length < 8) {
            errors.password = "Password must be at least 8 characters";
        } else if (!/^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?.]).+$/.test(password)) {
            errors.password = "Password must include uppercase and lowercase letters, a number, and a special character (@$!%*?.)";
        }

        if (password !== verifyPassword) {
            errors.verifyPassword = "Passwords do not match";
        }

        if (!role) {
            errors.role = "You must choose a role";
        }

        return errors;
    }

    return (
        <div className="auth-layout auth-layout--register">
            <div className="auth-aside">
                <h1 className="auth-aside-title">Join Us!</h1>
                <img src={Logo} alt="logo" className="auth-logo" />
                <p className="auth-aside-copy">
                    Create your account to access your classes, track your progress, and begin your learning journey.
                </p>
                <p className="auth-aside-link">
                    Learn more about LMS <a className="underline" href="https://github.com/ttbr225/p2-t5-lms">Here</a>
                </p>
            </div>
            <form onSubmit={handleSubmit} className="auth-form">
                <div className="auth-form-heading">
                    <h1 className="auth-title">Register</h1>
                    <p className="auth-subtitle">Enter your credentials below.</p>
                </div>
                <div className="auth-fields">
                    <Input label="Email" value={email} type="text" onChange={setEmail} error={errors.email} />
                    <Input label="First Name" value={firstName} type="text" onChange={setFirstName} error={errors.firstName} />
                    <Input label="Last Name" value={lastName} type="text" onChange={setLastName} error={errors.lastName} />
                    <Input label="Password" value={password} type="password" onChange={setPassword} error={errors.password} />
                    <Input label="Verify Password" value={verifyPassword} type="password" onChange={setVerifyPassword} error={errors.verifyPassword} />
                    <RadioButton choices={choices} question={question} error={errors.role} value={role} onChange={setRole} />
                    <p className="auth-switch">
                        Already have an account? <Link className="auth-link" to="/Login">Login</Link>
                    </p>
                    <p className="auth-error" role="alert">{errors.server}</p>
                    <Button label="Register" type="submit" disabled={!canSubmit()} className="guest-button guest-button--primary auth-submit" />
                </div>
            </form>
        </div>
    );
}

export default Register;
