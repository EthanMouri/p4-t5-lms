interface RadioButtonProps {
    question: string,
    value: string,
    choices: string[],
    onChange: (value: string) => void,
    error?: string,
}

function RadioButton({question, value, choices, onChange, error}: RadioButtonProps) {
    return (
        <div className="auth-role">
            <p>{question}</p>
            <label className="auth-role-hint" >Please select one: </label>
            <div className="auth-role-options">
                {choices.map((choice) => (
                    <label>
                        <input className="auth-radio" type="radio" value={choice} checked={value === choice} onChange={() => onChange(choice)} />
                        {choice}
                    </label>
                ))}
            </div>
            <p className="auth-error">{error}</p>
        </div>
    );
}

export default RadioButton;