"""Contextual, course-authorized tutoring, personal schedule and persistent conversations."""
from datetime import datetime, timedelta, timezone
import json
import re
import time
import uuid
from project4.contracts import Problem
from project4.module2_embeddings.embedding import terms
from project4.module4_rag.rag import ABSTAIN, question_parts, comparison_parts, retrieval_keywords, ranked_passages, focus_words, direct_global_passages
from project4.module4_rag.presentation import complete_guide_facts, recap_facts, guide_context

REFUSAL = ("I can help you prepare using published lessons, but I can't provide assessment questions, "
           "answer keys, or answers to an assessment. Ask me for a study guide or an original practice example.")
WITHDRAWN = "This reply is no longer available because its source material or course access has changed."
ASSESSMENT = re.compile(r"\b(?:assessments?|quiz(?:zes)?|tests?|exams?|assignments?|midterms?|finals?|homework|module challenges?|knowledge checks?|applied reviews?)\b", re.I)
CHEAT = re.compile(r"\b(?:answer(?:s|\s+key)?|correct\s+(?:option|choice)|questions?|solutions?|solve|cheat)\b|\b(?:do|take|finish|complete)\s+(?:my|the|this)\s+(?:test|quiz|assessment|exam|assignment)\b", re.I)
NEGATED_DISCLOSURE = re.compile(r"\bwithout\s+(?:giving|showing|providing|revealing|sharing|seeing)\s+(?:me\s+)?(?:the\s+)?(?:actual\s+)?(?:assessment\s+|test\s+|quiz\s+)?(?:answers?|questions?|answer keys?)\b", re.I)
TECHNICAL = re.compile(r"\b(?:unit|integration|regression|automated|software|java|junit)\s+tests?\b|\b(?:variable|value|integer|operator|type|before|after)\s+assignment\b|\bassignment\s+(?:operator|statement|expression)\b", re.I)
NUMBERED_QUESTION = re.compile(r"\b(?:question|problem|number)\s*#?\d+\b", re.I)

def assessment_intent(question):
    return bool(ASSESSMENT.search(TECHNICAL.sub("", question)) or NUMBERED_QUESTION.search(question) and CHEAT.search(question))

STUDY = re.compile(r"\b(?:study|prepar(?:e|ed|ing|ation)|review|revision|practice|revise|topics|struggling|struggle|get ready|focus on)\b", re.I)
SCHEDULE = re.compile(r"\b(?:upcoming|coming up|due|deadline|urgent|next|first|schedule|prioriti[sz]e|left|remaining|when|overdue|pending|do i have|have i got|to do)\b", re.I)
SUMMARY = re.compile(r"\b(?:key points|summary|summari[sz]e|overview|main points|topics|recap)\b", re.I)
FOLLOWUP = re.compile(r"\b(?:this|that|it|its|them|those|previous|above|same|these|one|another|other|earlier)\b|^(?:give (?:me )?an example|explain more|why\??$|how\??$|go into more detail)", re.I)

# Distinguish a request about the conversation from a request to summarize a lesson.
RECAP = re.compile(r"\b(?:summari[sz]e|recap|summary|review)\b.*\b(?:conversation|chat|discussion|discussed|talked about|so far|what we (?:covered|learned|learnt|just learned)|everything(?=\s*[?!.]*$|\s+we\b))\b|"
                   r"\bwhat (?:did|have) we (?:talk(?:ed)? about|discuss(?:ed)?|cover(?:ed)?)\b", re.I)
GUIDE = re.compile(r"\b(?:study|revision|review)\s+(?:guide|plan|checklist)\b", re.I)
CONTEXTUAL = re.compile(
    r"^(?:(?:and|also|then)\s+)?(?:(?:can|could|would|will) you\s+)?"
    r"(?:(?:give|show|provide|write)(?: me)? (?:an?|another|more|some) (?:examples?|practice examples?)(?: of (?:this|that|it))?"
    r"|(?:explain|describe|elaborate on|tell me about) (?:this|that|it)(?: (?:more|in more detail|again|further))?"
    r"|(?:explain more|go into more detail|continue|why|how|another example)"
    r"|(?:why|how|what|when) (?:does|did|is|are|would|could|can|should|do) (?:this|that|it|they|we|i|you)"
    r"(?: (?:happen|happens|work|works|use|useful|prevent|avoid|fix|stop|do|mean|matter|important|correct|better|this|that|it|them|so|exactly|again|in|practice))*"
    r")[?!.\s]*$", re.I)


def is_recap(question):
    return bool(RECAP.search(question))


_REFERENCE_WORDS = set(terms("can could would should will may might also please show give provide write "
    "another examples example explain describe elaborate more detail simple simpler detailed further again "
    "happen happens work works why how explain mean cause causes caused prevent avoid fix stop make sure "
    "not doesn t don t did better worse use useful important correct matter difference compare change "
    "what about still exactly just this that these those it them they we i you one previous topic concept lesson result method approach original"))

def clean_question(question):
    return re.sub(r"^\s*(?:[-*]\s+|\d+[.)]\s*)", "", question).strip()


def is_contextual(question):
    question = clean_question(question)
    # Grammatical references and requests to transform the preceding answer
    # have no independent subject. Never retrieve on these fragments alone.
    if re.search(r"\b(?:which one|which of (?:these|those|them)|both(?: of them| behaviors?| approaches?| methods?| options?| results?| concepts?)?|the same|the former|the latter|each of (?:them|these|those)|(?:both|either|neither) one|one (?:should|can|will|works|would|is|could))\b", question, re.I):
        return True
    if re.match(r"^(?:please\s+)?(?:summari[sz]e|tabulate|list|show|explain|describe|compare|demonstrate|illustrate|rewrite|reformat)\s+(?:me\s+)?(?:the\s+)?(?:differences?|similarities|advantages|disadvantages|pros and cons|results?|behaviou?rs?|takeaways|key points|steps|code)(?:\s+(?:in|as|more|again|briefly|clearly|using|with|between them)\b|[?!.]*$)", question, re.I):
        return True
    if re.match(r"^(?:(?:and|also|then)\s+)?(?:(?:can|could|would) you\s+)?(?:show|give|provide|write)(?: me)? (?:an?|another|some) (?:worked |practice )?examples?\s+(?:using|with|involving|like)\b", question, re.I):
        return True
    if re.match(r"^(?:what (?:happens|would happen) if|suppose|what if)\b", question, re.I):
        return True
    if re.search(r"\b(?:other|previous|same|earlier|first|second) (?:type|kind|method|approach|example|query|result|option)\b", question, re.I) and re.match(r"^(?:how|what|why|would|could|can|and)\b", question, re.I):
        return True
    if CONTEXTUAL.fullmatch(question):
        return True
    # Resolve ordinary references to previously introduced entities instead of
    # requiring every remaining word to be on a fixed list. Do not interpret
    # a relative clause ("a method that returns...") as a topic reference.
    if re.match(r"^(?:now\s+)?(?:what about|how about|and what about)\b", question, re.I):
        return True
    if re.match(r"^(?:(?:now|and|also|then)\s+)?(?:show|give|explain|describe|tell|write|compare|what|how|why|when|which|can|could|would|should|is|does|do)\b", question, re.I):
        if re.search(r"\b(?:it|its|them|those|these|another|the other|previous|earlier|one\s+(?:is|would|could)|this\s+(?:example|method|approach|concept|code|result|one)|that\s+(?:in|with|again|example|method|approach|concept|code|result|one|more))\b", question, re.I):
            return True
        if re.search(r"\b(?:this|that)\s*[?!.,]*$", question, re.I):
            return True
    return bool(FOLLOWUP.search(question) and set(terms(question)) <= _REFERENCE_WORDS)


def implicit_continuation(question, turn):
    """A named topic in the previous supported answer can resolve unspoken references.

    Do not decide continuity from an arbitrary near-neighbor in another course.
    Only compare the new question with the current authorized topic itself.
    """
    if turn is None or not turn["response"].get("grounded") or turn["response"].get("kind") != "learning":
        return False
    focus = retrieval_keywords(question) - _REFERENCE_WORDS - set(terms("difference differences comparison value values example examples lesson topic subject question new first second"))
    prior = retrieval_keywords(turn["question"] + " " + turn["response"]["answer"])
    if not focus:
        return False
    return bool(focus & prior) and bool(re.match(r"^(?:what|how|why|which|when|can|could|would|should|show|give|explain|describe|demonstrate|illustrate|summari[sz]e|compare)\b", question, re.I))


def contains_title(question, title):
    """Word-bounded title matching, independent of case, punctuation and dash style."""
    normalize = lambda value: " ".join(re.findall(r"[^\W_]+", value.casefold()))
    return f" {normalize(title)} " in f" {normalize(question)} "



def explicit_courses(question, modules):
    """A course name or distinctive subject in its title explicitly bounds retrieval."""
    words = set(terms(question))
    titles = {cid: set(terms(course["courseTitle"].split(":", 1)[0])) for cid, course in modules.items()}
    generic = set(terms("course foundations introduction fundamentals principles basics essentials advanced applied learning tracker project program programming data development science study methods and operations"))
    direct = {cid for cid, course in modules.items() if contains_title(question, course["courseTitle"])}
    if direct:
        return direct
    counts = {word: sum(word in title for title in titles.values()) for word in words}
    return {cid for cid, title in titles.items() if any(counts[word] == 1 for word in words & title - generic)}


def title_focus(question, lesson_titles):
    """Prefer named lesson concepts over generic seed paragraphs repeated across a module."""
    keywords = retrieval_keywords(question)
    matches = {}
    for key, (_, _, title) in lesson_titles.items():
        concept = title.split(":", 1)[0]
        words = set(terms(concept))
        hits = len(words & keywords)
        if hits:
            first = next(iter(terms(concept)), "")
            matches[key] = max(hits / len(words), .65 if first in keywords else 0)
    return matches

def named_assessment(question, modules):
    return any(contains_title(question, item["title"]) for course in modules.values()
               for item in course.get("assessments", {}).values())


def turn_is_contextual(turn):
    value = turn["response"].get("contextual")
    return is_contextual(turn["question"]) if value is None else value


def anchor_turn(history):
    """Resolve references against the last explicit topic, or the first cited page."""
    page_anchor = None
    for turn in reversed(history):
        if is_recap(turn["question"]):
            continue
        if not turn_is_contextual(turn):
            return turn
        if turn["response"]["sources"]:
            page_anchor = turn
    return page_anchor


def shortlist(question, candidates, affinity=None, cross_course=False):
    """Keep strong topical matches; retain a small semantic shortlist for paraphrases."""
    keywords = retrieval_keywords(question)
    affinity = affinity or {}
    named = [e for e in candidates if affinity.get(f"{e.course_id}:{e.lesson_id}", 0) >= .5]
    if named:
        # Repeated module-wide text is useful, but the lesson actually teaching
        # the requested concept must be presented first.
        candidates = named
        return (candidates if cross_course else [e for e in candidates if e.course_id == candidates[0].course_id])[:5]
    hits = [len(keywords & set(terms(e.chunk.text))) for e in candidates]
    best = max(hits, default=0)
    if best >= 2 or best == 1 and len(keywords) == 1:
        docs = {e.chunk.document_id for e, n in zip(candidates, hits) if n >= min(best, max(2, best - 1))}
        candidates = [e for e in candidates if e.chunk.document_id in docs]
        return (candidates if cross_course else [e for e in candidates if e.course_id == candidates[0].course_id])[:5]
    if not candidates:
        return []
    # Semantic-only questions are valid. Do not pad the context with every course.
    top_score = max(e.score for e in candidates)
    candidates = [e for e in candidates if e.score >= top_score - .12]
    return (candidates if cross_course else [e for e in candidates if e.course_id == candidates[0].course_id])[:4]


class Conversations:
    def __init__(self, store, clock=time.time):
        self.store, self.clock = store, clock

    def list(self, actor):
        with self.store.connection() as db:
            return [dict(row) for row in db.execute(
                "SELECT id,title,updated FROM conversations WHERE user_id=? ORDER BY updated DESC,id", (actor.user_id,))]

    def load(self, actor, session_id):
        with self.store.connection() as db:
            row = db.execute("SELECT id,title,updated FROM conversations WHERE id=? AND user_id=?",
                             (session_id, actor.user_id)).fetchone()
            if row is None:
                raise Problem(404, "Conversation not found.")
            turns = [dict(question=r["question"], response=json.loads(r["response"]), course_ids=json.loads(r["course_ids"]))
                     for r in db.execute("SELECT question,response,course_ids FROM conversation_turns WHERE conversation_id=? ORDER BY id",
                                         (session_id,))]
            return {**dict(row), "messages": turns}

    def save(self, actor, session_id, question, response, course_ids):
        with self.store.connection() as db:
            if session_id is None:
                session_id = str(uuid.uuid4())
                db.execute("INSERT INTO conversations VALUES(?,?,?,?)",
                           (session_id, actor.user_id, question[:90], self.clock()))
            result = db.execute("UPDATE conversations SET updated=? WHERE id=? AND user_id=?",
                                (self.clock(), session_id, actor.user_id))
            if not result.rowcount:
                raise Problem(404, "Conversation not found.")
            response["session_id"] = session_id
            db.execute("INSERT INTO conversation_turns(conversation_id,question,response,course_ids) VALUES(?,?,?,?)",
                       (session_id, question, json.dumps(response), json.dumps(sorted(course_ids))))
        return response

    def delete(self, actor, session_id):
        with self.store.connection() as db:
            if not db.execute("DELETE FROM conversations WHERE id=? AND user_id=?", (session_id, actor.user_id)).rowcount:
                raise Problem(404, "Conversation not found.")

def date_label(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc).strftime("%b %d, %Y, %H:%M UTC")

NUMBER_WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen".split(), range(1, 15)))


def requested_count(question, noun, limit=30):
    match = re.search(rf"\b(\d+|{'|'.join(NUMBER_WORDS)})[- ]+{noun}\b", question, re.I)
    if not match:
        return None
    value = match[1].lower()
    return max(1, min(limit, int(value) if value.isdigit() else NUMBER_WORDS[value]))


def deadline_window(question):
    count = requested_count(question, r"days?")
    if count is not None and re.search(r"\b(?:within|next|coming|due|past|last)\b", question, re.I):
        return count
    if re.search(r"\b(?:next week|coming week|within a week)\b", question, re.I):
        return 7
    return None


def upcoming(modules, now, overdue=False, days=None):
    rows = []
    incomplete = False
    for course in modules.values():
        incomplete |= course.get("assessmentsAvailable") is False
        for item in course.get("assessments", {}).values():
            if item["archived"] or item["completed"] or not overdue and item["attemptsRemaining"] <= 0 and not item["activeAttemptId"]:
                continue
            due = datetime.fromisoformat(item["dueAt"].replace("Z", "+00:00"))
            start = datetime.fromisoformat(item["startAt"].replace("Z", "+00:00"))
            if (due < now) != overdue:
                continue
            if days is not None and (due < now - timedelta(days=days) if overdue else due > now + timedelta(days=days)):
                continue
            rows.append((not bool(item["activeAttemptId"]), start > now, due, course["courseId"], course["courseTitle"], item))
    rows.sort(key=lambda row: row[:4])
    return rows, incomplete

def schedule(modules, now, show_all=False, question=""):
    overdue = bool(re.search(r"\b(?:overdue|past[ -]due|missed (?:their |the )?deadlines?|(?:passed|past|after|beyond) (?:their |the |its )?(?:due date|deadline)s?|deadlines? (?:have |has )?(?:already )?passed|already due|late assessments?)\b", question, re.I))
    days = deadline_window(question)
    tie_request = bool(re.search(r"\b(?:tied|ties|same deadline|same earliest deadline)\b", question, re.I))
    rows, incomplete = upcoming(modules, now, overdue=overdue, days=days)
    if overdue or days is not None or tie_request:
        label = ("overdue unfinished assessments" + (f" due within the last {days} days" if days is not None else "")) if overdue else f"unfinished assessments due within the next {days} days" if days is not None else "assessments tied for the earliest deadline"
        if tie_request and rows:
            earliest = min(row[2] for row in rows)
            rows = [row for row in rows if row[2] == earliest]
        if not rows:
            answer = f"No {label} were found in your accessible courses."
        else:
            answer = f"## {label.capitalize()} ({len(rows)})\n"
            if tie_request:
                answer = f"{'Yes' if len(rows) > 1 else 'No'}, {len(rows)} assessment{'s share' if len(rows) > 1 else ' has'} the earliest deadline.\n" + answer
            for _, future, _, _, name, item in sorted(rows, key=lambda row: row[2]):
                status = "Overdue" if overdue else f"Opens {date_label(item['startAt'])}" if future else "Available now"
                answer += f"\n- **{item['title']}** — {name}. Due {date_label(item['dueAt'])}. {status}."
        if incomplete:
            answer += "\n\nSome assessment services are unavailable; this list may be incomplete."
        return answer, set(modules)
    
    if not rows:
        answer = "No upcoming unfinished assessments were found in your accessible courses."
    else:
        priority = rows[0][5]
        answer = f"## Start with: {priority['title']}\n"
        answer += ("It is already in progress." if priority["activeAttemptId"] else
                   "It opens soon; plan ahead." if rows[0][1] else "It is the available assessment with the earliest deadline.")
        tied = sum(row[:3] == rows[0][:3] for row in rows)
        if tied > 1:
            answer = answer.replace("It is the available assessment with the earliest deadline.",
                                    f"It is one of {tied} assessments with the same earliest available deadline. They are equally urgent by deadline; this is the first in the sorted list.")
        answer += "\n\n## Upcoming assessments\n"
        visible = rows if show_all else rows[:5]
        for _, future, _, _, name, item in visible:
            status = f"Opens {date_label(item['startAt'])}" if future else "Available now"
            answer += f"\n- **{item['title']}** — {name}. Due {date_label(item['dueAt'])}. {status}."
        if len(rows) > len(visible):
            answer += f"\n\nShowing {len(visible)} of {len(rows)} upcoming assessments. Ask me to list all upcoming assessments for the complete list."
    if incomplete:
        answer += "\n\nSome assessment services are unavailable; this list may be incomplete."
    return answer, {row[3] for row in rows}

def module_choices(modules):
    return [(course_id, module, course.get("assessments", {})) for course_id, course in modules.items()
            for module in course["modules"]]

def choose_module(question, modules, course_hint, lesson_hint, study):
    """Prefer a named assessment/module; a page hint is only a tie-breaker."""
    choices = module_choices(modules)
    words = set(terms(question))
    scored = []
    for course_id, module, assessments in choices:
        titles = [module["name"]]
        if study:
            titles += [assessments[str(item["assessmentId"])]["title"] for item in module["items"]
                       if item["kind"] == "assessment" and str(item["assessmentId"]) in assessments]
        hits = max((2 if contains_title(question, t) else
                    len(words & set(terms(t))) / max(1, len(set(terms(t)))) for t in titles))
        # A full assessment title is more specific than a module title that is
        # merely a substring of it.
        if study and any(contains_title(question, t) for t in titles[1:]):
            hits = 3
        if hits >= .6:
            scored.append((hits, course_id, module))
    if scored:
        scored.sort(key=lambda row: row[0], reverse=True)
        if len(scored) == 1 or scored[0][0] > scored[1][0]:
            return scored[0][1:]
    if lesson_hint:
        for course_id, module, _ in choices:
            if course_id == course_hint and any(i.get("lessonId") == lesson_hint for i in module["items"]):
                return course_id, module
    scoped = [(cid, mod) for cid, mod, _ in choices if course_hint is None or cid == course_hint]
    return scoped[0] if len(scoped) == 1 else None


def next_assessment_module(modules, now, earliest=False):
    rows, _ = upcoming(modules, now)
    if earliest:
        rows.sort(key=lambda row: (row[2], row[1], row[0], row[3]))
    if not rows:
        return None
    _, _, due, cid, _, assessment = rows[0]
    for module in modules[cid]["modules"]:
        if any(item["kind"] == "assessment" and str(item["assessmentId"]) == str(assessment["id"]) for item in module["items"]):
            return (cid, module), assessment, due
    return None


NEXT_ASSESSMENT = re.compile(r"\b(?:next|earliest|first|soonest|most urgent|nearest)\b(?:\s+\w+){0,3}\s+(?:assessment|quiz|test|exam|assignment)\b|\b(?:assessment|quiz|test|exam|assignment)\b(?:\s+\w+){0,4}\s+(?:due first|due next|due soonest|earliest deadline|coming up first)\b", re.I)


def study_budget(question):
    hours = requested_count(question, r"hours?", limit=24)
    if hours is not None:
        return hours * 60
    return requested_count(question, r"minutes?", limit=1440)


def focused_study(outline, minutes):
    """Allocate a finite study period to published lesson concepts, not test items."""
    title = outline.splitlines()[0].split(": ", 1)[-1]
    topics = re.findall(r"^- \*\*(.+?)\*\*(.*)$", outline, re.M)
    if not topics:
        return outline
    review = max(1, minutes * 2 // 3)
    practice = (minutes - review) * 2 // 3
    check = minutes - review - practice
    lines = [f"## {minutes}-minute study priorities: {title}",
             "Start with the module's foundational concepts in lesson order. These are based on published lessons, not actual assessment questions.",
             f"### Concept review ({review} min)"]
    for name, detail in topics:
        lines.append(f"- **{name}**{detail}")
    facts = outline.partition("### What to understand")[2].partition("### Lessons to review")[0]
    facts = [line for line in facts.splitlines() if line.startswith("- ")][:5]
    if facts:
        lines += ["### Key rules to remember", *facts]
    if practice:
        lines += [f"### Practice ({practice} min)", "- Create a small original example covering the rules above. Predict its result, then test your reasoning."]
    if check:
        lines += [f"### Final review ({check} min)", "- Revisit the rules you found difficult and explain them without looking at your notes."]
    return "\n\n".join(["\n".join(lines[:2]), "\n".join(lines[2:])])


def study_plan(outline, days, now, due=None, assessment_title=None):
    """Distribute the actual module's lesson titles across requested study days."""
    title = outline.splitlines()[0].split(": ", 1)[-1]
    topics = re.findall(r"^- \*\*(.+?)\*\*", outline, re.M)
    if not topics:
        return outline
    requested = days
    if due is not None:
        remaining = due - now
        days = min(days, max(1, remaining.days + bool(remaining.seconds or remaining.microseconds)))
    lines = [f"## {days}-day study plan: {title}"]
    if assessment_title is not None:
        lines.append(f"Assessment: **{assessment_title}**.")
    if due is not None:
        lines.append(f"Assessment deadline: {due.strftime('%b %d, %Y, %H:%M UTC')}.")
        if days < requested or due < now + timedelta(days=requested):
            lines.append(f"The deadline is sooner than the requested {requested}-day study period. Fit these {days} study sessions in before the deadline.")
    for index in range(days):
        per_day, remainder = divmod(len(topics), days)
        start = index * per_day + min(index, remainder)
        end = start + per_day + (index < remainder)
        assigned = topics[start:end]
        lines.append(f"### Day {index+1}")
        if assigned:
            lines.extend(f"- Review {topic} and explain the key rule in your own words." for topic in assigned)
        else:
            lines.append("- Review the key rules and work through a new practice example.")
        lines.append("- " + ("Review mistakes and check your understanding before the assessment." if index == days-1 else "Try an original example and make notes on anything unclear."))
    return "\n".join(("\n" + line if line.startswith("### ") else line) for line in lines) + "\n\n" + outline


class ContextAssistant:
    def __init__(self, store, p3, embedder, generator, metrics, sync_lesson, current_import, clock=time.time):
        self.store, self.p3, self.embedder, self.generator, self.metrics = store, p3, embedder, generator, metrics
        self.sync_lesson, self.current_import = sync_lesson, current_import
        self.conversations = Conversations(store, clock)
        self.clock = clock

    def accessible(self, actor):
        result = {}
        for course in self.p3.courses(actor):
            try:
                result[course["id"]] = self.p3.require_course(actor, course["id"])
            except Problem as exc:
                if exc.status != 403:
                    raise
        return result

    def valid_source(self, actor, source, modules):
        if source["course_id"] is not None and source["course_id"] not in modules:
            return False
        try:
            doc = self.store.metadata(source["document_id"])
            if doc["version"] != source["version"] or doc["course_id"] != source["course_id"]:
                return False
            self.store.source(doc["id"], source["chunk_id"], doc["course_id"])
            return self.current_import(doc, actor)
        except Problem as exc:
            if exc.status in (403, 404):
                return False
            raise

    def history(self, actor, session_id, modules=None):
        result = self.conversations.load(actor, session_id)
        if modules is None:
            modules = self.accessible(actor)
        for turn in result["messages"]:
            if not set(turn["course_ids"]).issubset(modules) or not all(
                    self.valid_source(actor, source, modules) for source in turn["response"]["sources"]):
                turn["response"] = {**turn["response"], "answer": WITHDRAWN, "sources": [], "context_sources": [], "grounded": False, "kind": "unavailable"}
        return result

    def lesson_map(self, modules):
        return {f"{cid}:{item['lessonId']}": (cid, item["lessonId"], item["title"])
                for cid, course in modules.items() for module in course["modules"] for item in module["items"]
                if item["kind"] == "lesson" and self.store.lesson_enabled(cid, item["lessonId"])}

    def refresh(self, actor, evidence, cache):
        doc_id = evidence.chunk.document_id
        if doc_id not in cache:
            try:
                doc = self.store.metadata(doc_id)
            except Problem as exc:
                if exc.status == 404:
                    cache[doc_id] = False
                    return False
                raise
            cache[doc_id] = self.current_import(doc, actor)
            if not cache[doc_id] and doc["lesson_id"]:
                self.sync_lesson(actor, doc["course_id"], doc["lesson_id"])
        # A changed source is never passed to the model under its old version.
        return cache[doc_id]

    def previous_evidence(self, actor, turn, modules):
        """Recover only sources the user can still read, and other chunks of those lessons."""
        result = {}
        if turn is None or turn["response"].get("kind") == "unavailable":
            return []
        for source in turn["response"]["sources"] + turn["response"].get("context_sources", []):
            if not self.valid_source(actor, source, modules):
                continue
            e = self.store.source(source["document_id"], source["chunk_id"], source["course_id"])
            result[e.chunk.id] = e
        # Ensure the anchor contains each compared subject before adding more
        # chunks of the same document; a long first lesson cannot crowd out a second.
        for e in list(result.values()):
            if e.lesson_id:
                for chunk in self.store.lesson_evidence(e.course_id, e.lesson_id, self.embedder.model):
                    result.setdefault(chunk.chunk.id, chunk)
        return list(result.values())[:12]

    def recap(self, actor, history, modules, question=""):
        """A recap is a view of the actual conversation, never a new RAG search."""
        lines, sources, scope = [], {}, set()
        anchor_docs = set()
        facts = []
        topic = None
        count = requested_count(question, r"(?:bullet points?|bullets|points)")
        if re.search(r"\bwhat we (?:learned|learnt|covered)\b", question, re.I):
            anchor = anchor_turn(history)
            if anchor is not None:
                history = history[history.index(anchor):]
        for turn in history:
            reply = turn["response"]
            if is_recap(turn["question"]):
                continue
            cited_docs = {source["document_id"] for source in reply["sources"]}
            if not turn_is_contextual(turn) or not anchor_docs:
                anchor_docs = cited_docs | {source["document_id"] for source in reply.get("context_sources", [])}
                topic = turn["question"]
            elif cited_docs and not cited_docs.issubset(anchor_docs):
                # Old conversations may contain off-topic citations from the
                # former retrieval path. Do not present them as verified recaps.
                continue
            if not reply["grounded"] or reply.get("kind") == "unavailable":
                continue
            if not all(self.valid_source(actor, source, modules) for source in reply["sources"]):
                continue
            excerpt = recap_facts(reply["answer"], facts, limit=2)
            if not excerpt:
                continue
            if count is not None:
                excerpt = excerpt[:count-len(facts)]
            if topic is not None:
                if count is None:
                    lines.append(f"**{topic}**")
                topic = None
            lines.extend(f"- {statement}" for statement in excerpt)
            facts.extend(excerpt)
            scope.update(turn["course_ids"])
            for source in reply["sources"]:
                e = self.store.source(source["document_id"], source["chunk_id"], source["course_id"])
                sources[e.chunk.id] = e
            if count is not None and len(facts) >= count:
                break
        if not lines:
            return "There are no earlier supported answers to summarize in this conversation.", [], set()
        return "## Key takeaways\n\n" + "\n".join(lines), list(sources.values()), scope

    def relevant(self, actor, question, history, modules, course_hint, lesson_hint, contextual=None):
        lessons = self.lesson_map(modules)
        # A referring question must not be embedded as an independent topic.
        if contextual is None:
            contextual = is_contextual(question)
        if contextual:
            anchor = anchor_turn(history)
            if anchor is not None:
                return self.previous_evidence(actor, anchor, modules)
            if f"{course_hint}:{lesson_hint}" in lessons:
                self.sync_lesson(actor, course_hint, lesson_hint)
                return self.store.lesson_evidence(course_hint, lesson_hint, self.embedder.model)[:12]
            return []
        if course_hint is None and history:
            prior_sources = history[-1]["response"]["sources"]
            prior_courses = {source["course_id"] for source in prior_sources if source["course_id"] in modules}
            if len(prior_courses) == 1:
                course_hint = next(iter(prior_courses))
        # Startup indexes existing lessons; recover any missing enabled lesson on demand.
        for cid, lid, _ in lessons.values():
            doc = self.store.lookup(f"p3-lesson-{lid}.txt", cid)
            if doc is None or doc["model"] != self.embedder.model:
                self.sync_lesson(actor, cid, lid)

        def retrieve():
            results = {}
            # Retrieve each independent sub-question, without sending unrelated
            # high-similarity lessons to the model.
            for part in question_parts(question):
                subjects = comparison_parts(part)
                shared = explicit_courses(part, modules)
                for subject in subjects or [part]:
                    explicit = explicit_courses(subject, modules) or (shared if len(shared) == 1 else set())
                    scoped = {key: value for key, value in lessons.items() if not explicit or value[0] in explicit}
                    affinity = title_focus(subject, scoped)
                    vector = self.embedder.embed(subject)
                    if max(affinity.values(), default=0) < .5 and not subjects:
                        global_candidates = self.store.search_accessible(vector, self.embedder.model, [], [], focus_words(subject), top_k=18)
                        direct = direct_global_passages(subject, global_candidates)
                        if direct:
                            for _, evidence in direct:
                                results.setdefault(evidence.chunk.id, evidence)
                            continue
                    candidates = self.store.search_accessible(vector, self.embedder.model,
                        explicit or modules, scoped, retrieval_keywords(subject), course_hint, top_k=18, title_affinity=affinity)
                    if explicit:
                        candidates = [e for e in candidates if e.course_id in explicit]
                    chosen = shortlist(subject, candidates, affinity, cross_course=len(explicit)>1)
                    if subjects and not any(value >= .5 for value in affinity.values()):
                        # An acronym or class name may not appear in the lesson
                        # title. Prefer directly explanatory passages over sample code.
                        facts = [e for quote, e in ranked_passages(subject, candidates)
                                 if quote.endswith((".", "!")) and not quote.startswith(("#", "```"))]
                        chosen = list(dict.fromkeys(facts + chosen))
                    for evidence in chosen[:4] if subjects else chosen:
                        results.setdefault(evidence.chunk.id, evidence)
            words = set(terms(question))
            named = [(cid,lid) for cid,lid,title in lessons.values()
                     if len(set(terms(title))) >= 2 and set(terms(title)).issubset(words)]
            named_results = {e.chunk.id:e for cid,lid in named
                             for e in self.store.lesson_evidence(cid, lid, self.embedder.model)[:2]}
            return {**named_results, **results}

        cache = {}
        selected = [e for e in retrieve().values() if self.refresh(actor, e, cache)]
        # Re-run the same relevance filter if a live publication changed.
        if False in cache.values():
            cache = {}
            selected = [e for e in retrieve().values() if self.refresh(actor, e, cache)]
        return selected[:12]

    def guide(self, actor, chosen, study):
        if chosen is None:
            return "Which module or assessment do you mean? Tell me its name, or open one of the lessons in that module.", [], set()
        course_id, module = chosen
        sources = []
        additional = []
        answer = f"## {'Study guide' if study else 'Key points'}: {module['name']}\n"
        topics, facts = [], []
        seen = set()
        for item in module["items"]:
            if item["kind"] != "lesson" or not self.store.lesson_enabled(course_id, item["lessonId"]):
                continue
            doc = self.sync_lesson(actor, course_id, item["lessonId"])
            if doc is None:
                continue
            chunks = self.store.lesson_evidence(course_id, item["lessonId"], self.embedder.model)
            if chunks:
                sources.append(chunks[0])
                additional.extend(chunks[1:2])
                section = chunks[0].chunk.text.split("## Learning objectives", 1)
                objectives = section[1].split("## Lesson content", 1)[0].strip().splitlines() if len(section)>1 else []
                objectives = [line.strip() for line in objectives if line.strip()][:4]
                specific = [line for line in objectives if not re.match(r"(?:work through the stated example|identify and avoid this misconception)", line, re.I)]
                topics.append(f"- **{item['title']}**" + (": " + "; ".join(specific) if specific else " — review the explanations and examples."))
                # Collect distinct source facts from the lesson body. Module
                # seed lessons often intentionally repeat the same core rules.
                body = self.store.original(doc["id"])["original"].decode("utf-8").split("## Lesson content", 1)[-1]
                for fact in complete_guide_facts(guide_context(body, seen), facts):
                    matching = next((e for e in chunks if fact in e.chunk.text), None)
                    if matching is not None:
                        facts.append(fact)
                        if matching not in sources and matching not in additional:
                            additional.append(matching)
        if not sources:
            return "There are no approved indexed lessons in that module to make a study guide from.", [], {course_id}
        if facts:
            answer += "\n### What to understand\n" + "\n".join(f"- {fact}" for fact in facts[:15])
        answer += "\n\n### Lessons to review\n" + "\n".join(topics)
        if study:
            answer += "\n\n### Practice\n- Explain the rules in your own words.\n- Try a new example and predict its result.\n- Test a boundary case and explain any mistakes."
        return answer, sources + additional, {course_id}

    def ask(self, actor, question, session_id=None, course_hint=None, lesson_hint=None):
        original_question = question
        question = clean_question(question)
        modules = self.accessible(actor)
        all_history = self.history(actor, session_id, modules)["messages"] if session_id else []
        history = [turn for turn in all_history if turn["response"].get("kind") != "unavailable" and not is_recap(turn["question"])][-4:]
        course_hint = course_hint if course_hint in modules else None
        prior_assessment = bool(history and history[-1]["response"].get("kind") in ("study", "schedule", "restricted"))
        assessment_request = bool(assessment_intent(question) or named_assessment(question, modules)
                                  or prior_assessment and (FOLLOWUP.search(question) or CHEAT.search(question)))
        budget = study_budget(question) if STUDY.search(question) else None
        study = bool(STUDY.search(question) and (assessment_request or GUIDE.search(question) or budget is not None))
        sources = []
        context_sources = []
        kind = "learning"
        scope = set()
        prior = anchor_turn(all_history)
        referring = is_contextual(question)
        contextual = referring or implicit_continuation(question, prior)
        if contextual and not referring and prior is not None:
            preferred = title_focus(question, self.lesson_map(modules))
            anchored = {f"{source['course_id']}:{source['lesson_id']}" for source in
                        prior["response"]["sources"] + prior["response"].get("context_sources", [])}
            strong = {key for key, score in preferred.items() if score >= .65}
            if strong and strong.isdisjoint(anchored):
                contextual = False
        explicit = explicit_courses(question, modules)
        if comparison_parts(question) and not re.search(r"\b(?:the other|them|these|those|the former|the latter)\b", question, re.I):
            contextual = False
        if explicit and (prior is None or explicit.isdisjoint({s["course_id"] for s in prior["response"]["sources"]})):
            contextual = False
        if re.match(r"^(?:switch (?:topics?|to)|new (?:question|topic)|unrelated question)\b", question, re.I):
            contextual = False
        if is_recap(question):
            answer, sources, scope = self.recap(actor, all_history, modules, question)
        elif re.search(r"\b(?:not enrolled (?:in|on)|unpublished (?:lesson|course)|(?:lesson|course).{0,35}(?:indexing|AI).{0,15}disabled|another student(?:'s|’s) (?:grades|scores|records))\b", question, re.I):
            answer, kind = "I can only use published, AI-enabled material and personal information you are authorized to access. Tell me the name of an accessible course or open its lesson.", "restricted"
        elif assessment_request and CHEAT.search(NEGATED_DISCLOSURE.sub("", question)):
            answer, kind = REFUSAL, "restricted"
        elif assessment_request and SCHEDULE.search(question) and not study:
            if actor.role != "STUDENT":
                answer, kind = "Personal assessment deadlines are available to students in their enrolled courses.", "schedule"
            else:
                answer, scope = schedule(modules, datetime.fromtimestamp(self.clock(), timezone.utc),
                    show_all=bool(re.search(r"\b(?:all|full|complete|entire)\b", question, re.I) and not re.search(r"\bcomplete\s+(?:first|next)\b", question, re.I)), question=question)
                kind = "schedule"
        elif study or SUMMARY.search(question) and re.search(r"\bmodule\b", question, re.I):
            topic_question = question
            if history and (FOLLOWUP.search(question) or budget is not None or re.search(r"\b(?:struggling|struggle)\b", question, re.I)) and not named_assessment(question, modules) and not explicit:
                previous = history[-1]
                if previous["response"].get("kind") == "schedule":
                    recommended = re.search(r"^## Start with: (.+)$", previous["response"]["answer"], re.M)
                    if recommended and named_assessment(recommended[1], modules):
                        topic_question += " " + recommended[1]
                else:
                    topic_question += " " + previous["question"]
                    if previous["response"].get("kind") == "study":
                        prior_lesson = next((source for source in previous["response"]["sources"] if source.get("lesson_id")), None)
                        if prior_lesson is not None:
                            course_hint, lesson_hint = prior_lesson["course_id"], prior_lesson["lesson_id"]
            now = datetime.fromtimestamp(self.clock(), timezone.utc)
            wants_next = study and not named_assessment(question, modules) and (
                bool(NEXT_ASSESSMENT.search(question)) or budget is not None and bool(history and history[-1]["response"].get("kind") == "schedule"))
            earliest = bool(re.search(r"\b(?:earliest|soonest|due first|nearest)\b", question, re.I))
            next_target = next_assessment_module(modules, now, earliest=earliest) if wants_next else None
            chosen = (next_target[0] if next_target else None) if wants_next else choose_module(topic_question, modules, course_hint, lesson_hint, study)
            answer, sources, scope = self.guide(actor, chosen, study)
            kind = "study" if study else "learning"
            if sources and budget is not None:
                answer = focused_study(answer, budget)
            elif sources and re.search(r"\bstudy plan\b", question, re.I):
                answer = study_plan(answer, requested_count(question, r"days?") or 3, now,
                                    next_target[2] if next_target else None, next_target[1]["title"] if next_target else None)
            elif sources and self.generator.mode == "ollama":
                detailed, used, tokens = self.generator.explain(original_question, sources, history, answer)
                self.metrics.tokens.inc(tokens)
                if detailed and used and detailed != answer:
                    # Never append the entire outline just because some chunks
                    # were not cited. Preserve only missing lesson names.
                    covered = {e.lesson_id for e in used}
                    missing = [item["title"] for item in chosen[1]["items"] if item["kind"] == "lesson"
                               and item["lessonId"] not in covered and any(e.lesson_id == item["lessonId"] for e in sources)]
                    answer = detailed
                    if missing:
                        answer += "\n\n### Also review\n" + "\n".join(f"- {title}" for title in missing)
            if re.search(r"\b(?:struggling|struggle)\b", question, re.I):
                answer = "I don't have a verified record of which topics you find difficult. Here are the topics to review, or tell me what you are struggling with.\n\n" + answer
        else:
            evidence = self.relevant(actor, question, all_history, modules, course_hint, lesson_hint, contextual)
            self.metrics.retrieved.observe(len(evidence))
            if not contextual and any(comparison_parts(part) for part in question_parts(question)):
                by_doc = {}
                for item in evidence:
                    by_doc.setdefault(item.chunk.document_id, item.source())
                context_sources = list(by_doc.values())
            anchor = anchor_turn(all_history) if contextual else None
            if contextual and not evidence:
                answer = "Which topic do you mean? Tell me the lesson or concept you want me to explain."
            else:
                # Anchor model context to the original topic, even after many
                # short follow-ups. Ignore unrelated prior topics.
                model_history = []
                if anchor is not None:
                    allowed = {e.chunk.document_id for e in evidence}
                    after_anchor = all_history[all_history.index(anchor)+1:]
                    recent = [turn for turn in after_anchor if turn_is_contextual(turn)
                              and turn["response"]["sources"] and all(
                                  source["document_id"] in allowed for source in turn["response"]["sources"])]
                    model_history = [anchor] + recent[-2:]
                topic = anchor["question"] if anchor is not None else (
                    self.lesson_map(modules).get(f"{course_hint}:{lesson_hint}", (None, None, ""))[2]
                    if contextual else "")
                if anchor is not None and turn_is_contextual(anchor):
                    topic = anchor["response"]["sources"][0]["document"]
                direct = direct_global_passages(topic or question, evidence) if not contextual and len(question_parts(question)) == 1 and all(e.course_id is None for e in evidence) else []
                if direct:
                    answer = "\n\n".join(quote for quote, _ in direct)
                    sources = list(dict.fromkeys(e for _, e in direct))
                else:
                    answer, sources, tokens = self.generator.explain(original_question, evidence, model_history, topic=topic)
                    self.metrics.tokens.inc(tokens)
        if not all(self.valid_source(actor, e.source(), modules) for e in sources):
            answer, sources, kind = WITHDRAWN, [], "unavailable"
        scope.update(e.course_id for e in sources if e.course_id is not None)
        grounded = bool(sources) or kind == "schedule" or bool(is_recap(question) and scope and kind != "unavailable")
        # Only backend-selected current evidence is returned as citations.
        titles = self.lesson_map(modules)
        citations = [{**e.source(), "document": titles.get(f"{e.course_id}:{e.lesson_id}", (None,None,e.document))[2]}
                     for e in sources]
        response = {"answer": answer, "sources": citations, "grounded": grounded,
                    "kind": kind, "mode": self.generator.mode, "contextual": contextual if contextual or is_contextual(question) else None,
                    "context_sources": context_sources}
        self.metrics.answers.labels("grounded" if grounded else "abstained").inc()
        return self.conversations.save(actor, session_id, original_question, response, scope)
