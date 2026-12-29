import { useMemo, useState } from 'react';
import { Link } from 'react-router';
import { LuChevronDown } from 'react-icons/lu';

import "./LessonList.css";

export interface LessonListItem {
  id: string | number;
  type: 'lesson' | 'assignment';
  name: string;
  Class: string;
  lessonRoute: string;
  dueDate: string | Date | null;
  createdAt?: string | Date | null;
  totalPoints: number | null;
  earnedPoints?: number | null;
  feedback?: string | null;
  isArchived: boolean;
  isCompleted: boolean;
}

interface LessonListProps {
  items: LessonListItem[];
  currentTime: number;
  isStudent: boolean;
}

type LessonGroup =
  | 'late'
  | 'current'
  | 'completed'
  | 'lessons'
  | 'oldAssignments'
  | 'currentAssignments'
  | 'archived';

const groupLabels: Record<LessonGroup, string> = {
  late: 'Late Assignments',
  current: 'Current Lessons & Assignments',
  completed: 'Completed Assignments and Lessons',
  lessons: 'Lessons',
  oldAssignments: 'Old Assignments',
  currentAssignments: 'Current Assignments',
  archived: 'Archived',
};

const studentGroupOrder: LessonGroup[] = ['late', 'current', 'completed', 'archived'];
const teacherGroupOrder: LessonGroup[] = ['lessons', 'oldAssignments', 'currentAssignments', 'archived'];

function getDueTime(dueDate: LessonListItem['dueDate']): number | undefined {
  if (!dueDate) return undefined;
  const timestamp = new Date(dueDate).getTime();
  return Number.isNaN(timestamp) ? undefined : timestamp;
}

function getGroup(item: LessonListItem, now: number, isStudent: boolean): LessonGroup {
  if (isStudent && item.isCompleted) return 'completed';
  if (item.isArchived) return 'archived';

  if (!isStudent && item.type === 'lesson') return 'lessons';

  const dueTime = item.type === 'assignment' ? getDueTime(item.dueDate) : undefined;
  if (isStudent) return dueTime !== undefined && dueTime < now ? 'late' : 'current';
  return dueTime !== undefined && dueTime < now ? 'oldAssignments' : 'currentAssignments';
}

function getCreationTime(createdAt: LessonListItem['createdAt']): number {
  if (!createdAt) return Number.NEGATIVE_INFINITY;
  const timestamp = new Date(createdAt).getTime();
  return Number.isNaN(timestamp) ? Number.NEGATIVE_INFINITY : timestamp;
}

function compareDueDates(a: LessonListItem, b: LessonListItem, descending = false): number {
  const dueA = getDueTime(a.dueDate);
  const dueB = getDueTime(b.dueDate);
  if (dueA === undefined) return dueB === undefined ? 0 : 1;
  if (dueB === undefined) return -1;
  return descending ? dueB - dueA : dueA - dueB;
}

function compareItems(
  group: LessonGroup,
  a: LessonListItem,
  b: LessonListItem,
  currentTime: number,
): number {
  if (group === 'archived') {
    const dueA = getDueTime(a.dueDate);
    const dueB = getDueTime(b.dueDate);
    if (dueA === undefined) return dueB === undefined ? 0 : 1;
    if (dueB === undefined) return -1;
    return Math.abs(dueA - currentTime) - Math.abs(dueB - currentTime);
  }

  if (a.type !== b.type) return a.type === 'assignment' ? -1 : 1;
  if (a.type === 'assignment') {
    return compareDueDates(a, b, group === 'completed' || group === 'oldAssignments');
  }
  return getCreationTime(b.createdAt) - getCreationTime(a.createdAt);
}

function formatDueDate(dueDate: LessonListItem['dueDate']): string {
  const timestamp = getDueTime(dueDate);
  if (timestamp === undefined) return '—';
  return new Date(timestamp).toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

function getDateTimeAttribute(dueDate: LessonListItem['dueDate']): string | undefined {
  const timestamp = getDueTime(dueDate);
  return timestamp === undefined ? undefined : new Date(timestamp).toISOString();
}

function LessonRow({
  item,
  group,
  isStudent,
}: {
  item: LessonListItem;
  group: LessonGroup;
  isStudent: boolean;
}) {
  const feedback = item.feedback?.trim();
  const showsEarnedPoints = isStudent && group === 'completed';
  const showsViewButton = !isStudent || group !== 'completed' || item.totalPoints === null;

  return (
    <article className="lesson-list__item">
      <div className="lesson-list__row">
        <div className="lesson-list__name">
          <span className="lesson-list__title">{item.name}</span>
          <span className="lesson-list__class">Class: {item.Class}</span>
        </div>
        <time className="lesson-list__due-date" dateTime={getDateTimeAttribute(item.dueDate)}>
          {formatDueDate(item.dueDate)}
        </time>
        <span className="lesson-list__points" aria-label={showsEarnedPoints ? 'Earned points / total points' : 'Total points'}>
          {showsEarnedPoints
            ? `${item.earnedPoints ?? ''} / ${item.totalPoints ?? ''}`
            : item.totalPoints ?? ''}
        </span>
        <div className="lesson-list__actions">
          {feedback ? (
            <details className="lesson-list__feedback">
              <summary aria-label={`Show feedback for ${item.name}`}>
                <LuChevronDown aria-hidden="true" />
              </summary>
              <div className="lesson-list__feedback-content">
                <strong>Feedback</strong>
                <p>{feedback}</p>
              </div>
            </details>
          ) : null}
          {showsViewButton ? (
            <Link
              className="lesson-list__view-button"
              data-lesson-route={item.lessonRoute}
              to={item.lessonRoute}
              aria-label={`View ${item.name}`}
            >
              View
            </Link>
          ) : null}
        </div>
      </div>
    </article>
  );
}

export default function LessonList({ items, currentTime, isStudent }: LessonListProps) {
  const [expanded, setExpanded] = useState<Record<LessonGroup, boolean>>({
    late: true,
    current: true,
    completed: true,
    lessons: true,
    oldAssignments: true,
    currentAssignments: true,
    archived: true,
  });
  const groupOrder = isStudent ? studentGroupOrder : teacherGroupOrder;
  const groups = useMemo(() => {
    const grouped: Record<LessonGroup, LessonListItem[]> = {
      late: [],
      current: [],
      completed: [],
      lessons: [],
      oldAssignments: [],
      currentAssignments: [],
      archived: [],
    };
    items.forEach((item) => grouped[getGroup(item, currentTime, isStudent)].push(item));
    groupOrder.forEach((group) =>
      grouped[group].sort((a, b) => compareItems(group, a, b, currentTime)),
    );

    return grouped;
  }, [currentTime, isStudent, items, groupOrder]);

  return (
    <section className="lesson-list" aria-labelledby="lesson-list-title">
      <header className="lesson-list__header">
        <h1 id="lesson-list-title">Lessons &amp; Assignments</h1>
      </header>

      {groupOrder.map((group) => (
        <section className="lesson-list__section" key={group} aria-labelledby={`lesson-list-${group}`}>
          <h2 id={`lesson-list-${group}`}>
            {groupLabels[group]}{" "}
            <span className="lesson-list__count">{groups[group].length}</span>{" "}
            <button
              className="lesson-list__toggle"
              type="button"
              aria-expanded={expanded[group]}
              aria-controls={`lesson-list-${group}-content`}
              onClick={() =>
                setExpanded((current) => ({ ...current, [group]: !current[group] }))
              }
            >
              {expanded[group] ? 'Hide' : 'Show'}
              <LuChevronDown aria-hidden="true" />
            </button>
          </h2>
          <div id={`lesson-list-${group}-content`} hidden={!expanded[group]}>
            {groups[group].length ? (
              <div className="lesson-list__items">
                <div className="lesson-list__column-headings" aria-hidden="true">
                  <span>Lesson / Assignment</span>
                  <span>Due date</span>
                  <span>{isStudent && group === 'completed' ? 'Score' : 'Total points'}</span>
                  <span />
                </div>
                {groups[group].map((item) => (
                  <LessonRow key={item.id} item={item} group={group} isStudent={isStudent} />
                ))}
              </div>
            ) : (
              <p className="lesson-list__empty">No {groupLabels[group].toLowerCase()} lessons or assessments.</p>
            )}
          </div>
        </section>
      ))}
    </section>
  );
}
