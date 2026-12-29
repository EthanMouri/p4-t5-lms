
import education from "../assets/education.png";
import Logo from "../assets/LMS.png";
import { Link } from "react-router";
import "../styles/guest.css";

function About() {
    return (
        <div className="guest-page">

            <div className="guest-shell">

                <nav className="guest-nav">

                    <Link to="/" className="guest-brand">
                        <img
                            src={Logo}
                            alt="LMS Logo"
                            className="guest-logo"
                        />
                    </Link>

                    <div className="guest-links">
                        <a href="#home" className="guest-link">
                            Home
                        </a>

                        <a href="#features" className="guest-link">
                            Features
                        </a>

                        <a
                            href="https://github.com/ttbr225/p2-t5-lms"
                            target="_blank"
                            rel="noopener noreferrer"
                            className="guest-link"
                        >
                            GitHub ↗
                        </a>
                    </div>

                    <div className="guest-actions">
                        <Link
                            to="/login"
                            className="guest-link"
                        >
                            Login
                        </Link>

                        <Link
                            to="/register"
                            className="guest-button guest-button--primary"
                        >
                            Get Started
                        </Link>
                    </div>

                </nav>

                <main
                    id="home"
                    className="guest-hero"
                >
                    <div className="guest-hero-image">
                        <img
                            src={education}
                            alt="Education illustration"
                            className="guest-illustration"
                        />
                    </div>

                    <div className="guest-hero-copy">
                        <h1 className="guest-hero-title">
                            Learn without limits.
                            <span className="guest-title-accent">
                                {" "}Teach with purpose.
                            </span>
                        </h1>

                        <p className="guest-hero-description">
                            Discover a better way to manage your education.
                            Connect with instructors, explore courses, complete
                            assessments, and track your learning journey.
                            Everything you need to succeed, all in one place.
                        </p>

                        <div className="guest-actions">
                            <Link
                                to="/register"
                                className="guest-button guest-button--primary"
                            >
                                Get Started
                            </Link>

                            <Link
                                to="/login"
                                className="guest-button guest-button--outline"
                            >
                                Welcome Back
                            </Link>
                        </div>
                    </div>
                </main>

                <section id="features" className="guest-features">
                    <h2 className="guest-feature-title">
                        Everything you need to succeed
                    </h2>

                    <div className="guest-feature-grid">
                        <div className="guest-feature-card">
                            <h3 className="guest-feature-heading">
                                Course Management
                            </h3>
                            <p className="guest-feature-description">
                                Explore courses, access learning materials,
                                and stay organized.
                            </p>
                        </div>

                        <div className="guest-feature-card">
                            <h3 className="guest-feature-heading">
                                Assessments
                            </h3>
                            <p className="guest-feature-description">
                                Complete assessments and monitor your
                                academic progress.
                            </p>
                        </div>

                        <div className="guest-feature-card">
                            <h3 className="guest-feature-heading">
                                Student Feedback
                            </h3>
                            <p className="guest-feature-description">
                                Share experiences and connect through
                                meaningful course reviews.
                            </p>
                        </div>
                    </div>
                </section>

                <footer className="guest-footer">
                    <p>© 2026 LMS. All rights reserved.</p>

                    <a
                        href="https://github.com/ttbr225/p2-t5-lms"
                        target="_blank"
                        rel="noopener noreferrer"
                        className="guest-link"
                    >
                        View Project on GitHub ↗
                    </a>
                </footer>

            </div>
        </div>
    );
}

export default About;
