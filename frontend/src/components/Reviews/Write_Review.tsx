import { useEffect, useRef, useState } from "react";
import type { ReviewData } from "./Review";
import "./reviews.css";
import {
    getReviewByStudentIdAndClassId,
    postReview,
    putReview,
} from "../../api/ReviewAPIService";
import type { ReviewSubmission } from "../../api/ReviewAPIService";

interface WriteReviewProps {
    userId: number;
    classId: number;
    className: string;
    instructorName?: string;
    existingReview?: ReviewData | null;
    onSubmit?: (review: Partial<ReviewData>) => void;
}

// Keep the form and its saved-review state isolated to one student/course.
function WriteReview(props: WriteReviewProps) {
    return <ReviewForm key={`${props.userId}:${props.classId}`} {...props} />;
}

function ReviewForm({
    userId,
    classId,
    className,
    instructorName,
    existingReview,
    onSubmit,
}: WriteReviewProps) {
    const [reviewFromApi, setReviewFromApi] = useState<ReviewSubmission | null>(null);
    const isEditing = Boolean(existingReview ?? reviewFromApi);
    const [isLoadingReviewState, setIsLoadingReview] = useState(!existingReview);
    const isLoadingReview = !existingReview && isLoadingReviewState;
    const [isSubmitting, setIsSubmitting] = useState(false);
    const saving = useRef(false);
    const [submitError, setSubmitError] = useState<string | null>(null);
    const [loadError, setLoadError] = useState<string | null>(null);

    const [rating, setRating] = useState(
        existingReview?.rating ?? 5
    );

    const [teacherScore, setTeacherScore] = useState(
        existingReview?.teacherScore ?? 5
    );

    const [contentScore, setContentScore] = useState(
        existingReview?.contentScore ?? 5
    );

    const [pacingScore, setPacingScore] = useState(
        existingReview?.pacingScore ?? 5
    );

    const [reviewText, setReviewText] = useState(
        existingReview?.reviewText ?? ""
    );

    useEffect(() => {
        let isCancelled = false;

        if (existingReview) return;

        getReviewByStudentIdAndClassId(userId, classId)
            .then((review) => {
                if (!isCancelled) {
                    setReviewFromApi(review);
                    if (review) {
                        setRating(review.rating);
                        setTeacherScore(review.teacherScore);
                        setContentScore(review.contentScore);
                        setPacingScore(review.pacingScore);
                        setReviewText(review.reviewText);
                    }
                }
            })
            .catch((error: unknown) => {
                if (!isCancelled) {
                    setLoadError(
                        error instanceof Error
                            ? error.message
                            : "Failed to load your review."
                    );
                }
            })
            .finally(() => {
                if (!isCancelled) {
                    setIsLoadingReview(false);
                }
            });

        return () => {
            isCancelled = true;
        };
    }, [classId, existingReview, userId]);

    async function handleSubmit(
        e: React.FormEvent<HTMLFormElement>
    ) {
        e.preventDefault();
        if (isLoadingReview || saving.current) return;
        saving.current = true;
        setIsSubmitting(true);
        setSubmitError(null);

        const review = {
            userId,
            classId,
            rating,
            teacherScore,
            contentScore,
            pacingScore,
            reviewText,
        };

        try {
            if (isEditing) {
                await putReview(review);
            } else {
                await postReview(review);
            }
            // A successful POST now represents an existing review. Subsequent
            // submissions must use PUT, without waiting for a page refresh.
            setReviewFromApi(review);
            setLoadError(null);
            onSubmit?.({
                ...review,
                className,
                instructorName,
            });
        } catch (error) {
            setSubmitError(
                error instanceof Error
                    ? error.message
                    : "Failed to submit review."
            );
        } finally {
            saving.current = false;
            setIsSubmitting(false);
        }
    }

    return (
        <div className="review-form-shell"
        >
            <form
                onSubmit={handleSubmit} className="review-form"
            >
                <h2>
                    {isEditing
                        ? "Edit Review"
                        : "Leave a Review:"}
                </h2>

                <p>
                    <strong>{className}</strong>
                </p>

                {instructorName && (
                    <p>Instructor: {instructorName}</p>
                )}

                <div className="review-rating-field">
                    <label>
                        Overall Rating
                        <br />
                        <select
                            value={rating}
                            onChange={(e) =>
                                setRating(Number(e.target.value))
                            }
                        >
                            {[1, 2, 3, 4, 5].map((value) => (
                                <option
                                    key={value}
                                    value={value}
                                >
                                    {value}/5
                                </option>
                            ))}
                        </select>
                    </label>
                </div>

                <div className="review-rating-field">
                    <label>
                        Teacher Score
                        <br />
                        <select
                            value={teacherScore}
                            onChange={(e) =>
                                setTeacherScore(
                                    Number(e.target.value)
                                )
                            }
                        >
                            {[1, 2, 3, 4, 5].map((value) => (
                                <option
                                    key={value}
                                    value={value}
                                >
                                    {value}/5
                                </option>
                            ))}
                        </select>
                    </label>
                </div>

                <div className="review-rating-field">
                    <label>
                        Content Score
                        <br />
                        <select
                            value={contentScore}
                            onChange={(e) =>
                                setContentScore(
                                    Number(e.target.value)
                                )
                            }
                        >
                            {[1, 2, 3, 4, 5].map((value) => (
                                <option
                                    key={value}
                                    value={value}
                                >
                                    {value}/5
                                </option>
                            ))}
                        </select>
                    </label>
                </div>

                <div className="review-rating-field">
                    <label>
                        Pacing Score
                        <br />
                        <select
                            value={pacingScore}
                            onChange={(e) =>
                                setPacingScore(
                                    Number(e.target.value)
                                )
                            }
                        >
                            {[1, 2, 3, 4, 5].map((value) => (
                                <option
                                    key={value}
                                    value={value}
                                >
                                    {value}/5
                                </option>
                            ))}
                        </select>
                    </label>
                </div>

                <div className="review-feedback-field">
                    <label>
                        Feedback:
                        <br />
                        <textarea
                            rows={5}
                            value={reviewText}
                            onChange={(e) =>
                                setReviewText(
                                    e.target.value
                                )
                            }
                            placeholder="Share your thoughts about the course..."
                            style={{
                                width: "100%",
                                resize: "vertical",
                            }}
                        />
                    </label>
                </div>

                {submitError && (
                    <p role="alert" className="review-error">
                        {submitError}
                    </p>
                )}

                {loadError && (
                    <p role="alert" className="review-error">
                        {loadError}
                    </p>
                )}

                <button
                    type="submit"
                    disabled={
                        isLoadingReview ||
                        isSubmitting
                    } className="review-submit"
                >
                    {isLoadingReview
                        ? "Loading Review..."
                        : isSubmitting
                          ? "Saving..."
                          : isEditing
                            ? "Edit Review"
                            : "Submit Review"}
                </button>
            </form>
        </div>
    );
}

export default WriteReview;
