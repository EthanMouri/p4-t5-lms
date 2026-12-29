interface InputProps {
    label: string,
    value: string,
    type: 'text' | 'email' | 'password',
    onChange: (value: string) => void,
    error?: string,
}

function Input({ label, value, type, onChange, error }: InputProps) {
    function handleChange(event: React.ChangeEvent<HTMLInputElement>) {
        onChange(event.target.value);
    }

    return (
        <div className="auth-field">
            <label htmlFor={label} className="auth-label">{ label }</label>
            <input id={label} name={label} type={type} placeholder={`Enter your ${label}`} value={value.trim()} onChange={handleChange} className="auth-input" />
            <p className="auth-error">{error}</p>
        </div>
    )
}

export default Input