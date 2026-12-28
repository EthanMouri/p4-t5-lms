import { describe, expect, it } from "vitest";
import { getImageUrl } from "./image";
import { getYouTubeVideo } from "./youtube";
import { getLearningContentErrorMessage } from "./getLearningContentErrorMessage";
import { hasLessonContent } from "./Lessons/hasLessonContent";
import { normalizeLessonEditorLanguage } from "./Lessons/lessonEditorOptions";
import { validateLesson } from "../features/learningContent/validateLesson";
import { canManageCourse, courseModulesPath, lessonEditorPath, lessonViewPath,moduleItemKey,sameModuleId } from "../features/learningContent/learningContent";
import { assessmentPath,attemptPath,rosterPath,previewPath,assessmentEditorPath,scoreBand,formatAssessmentScore,availability,dateLabel } from "../features/assessments/assessment";
import { isUser, type User } from "../interfaces/User";
import { toFrontendRole } from "./toFrontendRole";
import type { Lesson } from "../interfaces/Lessons/Lesson";

it("validates external image and video links before rendering",()=>{
  expect(getImageUrl(" https://example.test/a.png ")).toBe("https://example.test/a.png");
  for(const bad of ["bad","http://example.test","https://user@example.test","https://:pw@example.test"]) expect(getImageUrl(bad)).toBeNull();
  for(const bad of [undefined,"","bad","http://youtu.be/abcdefghijk","https://example.test/abcdefghijk","https://a@youtu.be/abcdefghijk","https://:p@youtu.be/abcdefghijk","https://youtu.be:123/abcdefghijk","https://youtu.be/abc","https://www.youtube.com/watch"]) expect(getYouTubeVideo(bad)).toBeNull();
  for(const path of ["https://youtu.be/abcdefghijk","https://www.youtube.com/watch?v=abcdefghijk","https://m.youtube.com/shorts/abcdefghijk","https://youtube.com/embed/abcdefghijk"])
    expect(getYouTubeVideo(path)?.embedUrl).toBe("https://www.youtube.com/embed/abcdefghijk");
  expect(getYouTubeVideo("https://youtube.com/channel/a")?.embedUrl).toBeNull();
});
it("checks rich lesson content and validates field errors",()=>{
  expect(hasLessonContent()).toBe(false);
  expect(hasLessonContent({type:"image",attrs:{src:"https://example.test/a"}})).toBe(true);
  expect(hasLessonContent({type:"image",attrs:{src:3}})).toBe(false);
  expect(hasLessonContent({type:"image",attrs:{src:"bad"}})).toBe(false);
  expect(hasLessonContent({type:"horizontalRule"})).toBe(true);
  expect(hasLessonContent({type:"text",text:"   "})).toBe(false);
  expect(hasLessonContent({type:"doc",content:[{type:"text",text:"a"}]})).toBe(true);
  expect(hasLessonContent({type:"doc",content:[]})).toBe(false);
  expect(normalizeLessonEditorLanguage("python")).toBe("python");
  expect(normalizeLessonEditorLanguage("unknown")).toBe("java");
  const lesson:Lesson={id:"l",moduleId:"m",name:"Java",learningObjectives:["Learn"],description:{type:"text",text:"Useful"},practiceActivity:{type:"text",text:"Do"},practiceSolution:{type:"text",text:"Solve"},videoUrl:"https://youtu.be/abcdefghijk",practiceQuestions:[{id:"q",prompt:"Test",options:[{id:"a",text:"A"},{id:"b",text:"B"}],correctOptionId:"a"}]};
  expect(validateLesson(lesson)).toEqual([]);
  const invalid={...lesson,name:" ",learningObjectives:[" "],description:{type:"doc"},videoUrl:"bad",practiceActivity:undefined,practiceQuestions:[
    {id:"",prompt:"",options:[{id:"",text:""}],correctOptionId:"missing"},
    {id:"q",prompt:"Q",options:[{id:"a",text:"A"},{id:"a",text:"B"}],correctOptionId:"a"},
    {id:"q",prompt:"Q",options:[{id:"a",text:"A"},{id:"b",text:"B"}],correctOptionId:"a"},
  ]} as unknown as Lesson;
  const errors=validateLesson(invalid);
  expect(errors).toHaveLength(13);
  expect(validateLesson({...lesson,learningObjectives:[],videoUrl:undefined,practiceQuestions:undefined})).toHaveLength(1);
});
it("maps backend errors while preserving safe field messages",()=>{
  for(const status of [401,403,409,400,404,503,500,429]) {
    expect(getLearningContentErrorMessage({isAxiosError:true,response:{status,data:null}})).toBeTruthy();
  }
  expect(getLearningContentErrorMessage({isAxiosError:true,response:{status:400,data:{message:"Bad field"}}})).toBe("Bad field");
  expect(getLearningContentErrorMessage({isAxiosError:true,response:{status:400,data:{message:42}}})).toContain("invalid");
  expect(getLearningContentErrorMessage({isAxiosError:true,response:{status:400,data:{}}})).toContain("invalid");
  expect(getLearningContentErrorMessage({isAxiosError:true,response:{status:400,data:"bad"}})).toContain("invalid");
  expect(getLearningContentErrorMessage({isAxiosError:true,response:{status:500,data:{message:"SECRET"}}})).not.toContain("SECRET");
  expect(getLearningContentErrorMessage({isAxiosError:true})).toContain("load");
  expect(getLearningContentErrorMessage(new Error("bad"),"save")).toContain("save");
});
it("uses stable course and assessment identifiers and role checks",()=>{
  expect(moduleItemKey({kind:"lesson",lessonId:"l"})).toBe("lesson:l");
  expect(moduleItemKey({kind:"assessment",assessmentId:7})).toBe("assessment:7");
  expect(sameModuleId("7","7")).toBe(true);
  expect(canManageCourse({id:1,role:"admin",teachingCourseIds:[]},7)).toBe(true);
  expect(canManageCourse({id:1,role:"teacher",teachingCourseIds:[7]},7)).toBe(true);
  expect(canManageCourse({id:1,role:"teacher",teachingCourseIds:[]},7)).toBe(false);
  expect(canManageCourse({id:1,role:"student",teachingCourseIds:[7]},7)).toBe(false);
  expect(courseModulesPath(7)).toBe("/dashboard/courses/7/modules");
  expect(lessonEditorPath(7,"m/x")).toContain("m%2Fx/lessons/new");
  expect(lessonEditorPath(7,"m","l/x")).toContain("l%2Fx/edit");
  expect(lessonViewPath(7,"l/x")).toContain("l%2Fx");
  expect(assessmentPath(3)).toContain("/3");
  expect(attemptPath(3,"a/b")).toContain("a%2Fb");
  expect(rosterPath(3)).toContain("/students");
  expect(previewPath(3)).toContain("/preview");
  expect(assessmentEditorPath(7,"m")).toContain("/new");
  expect(assessmentEditorPath(7,"m",3)).toContain("/3/edit");
  expect(scoreBand({earnedPoints:0,totalPoints:0})).toBe("red");
  expect(scoreBand({earnedPoints:70,totalPoints:100})).toBe("yellow");
  expect(scoreBand({earnedPoints:85,totalPoints:100})).toBe("light-green");
  expect(scoreBand({earnedPoints:90,totalPoints:100})).toBe("dark-green");
  expect(formatAssessmentScore({earnedPoints:0,totalPoints:0})).toBe("0/0 (0%)");
  const a={startAt:"2026-12-01",dueAt:"2026-12-30"};
  expect(availability(a,Date.parse("2026-11-30"))).toBe("future");
  expect(availability(a,Date.parse("2026-12-02"))).toBe("open");
  expect(availability(a,Date.parse("2026-12-30"))).toBe("closed");
  expect(dateLabel(a.startAt)).toBeTruthy();
});
describe("authenticated user validation",()=>{
  const user:User={userId:1,email:"a@example.test",firstName:"A",lastName:"B",role:"ADMIN"};
  it("accepts exactly the established identity shape",()=>{
    for(const role of ["ADMIN","TEACHER","STUDENT"] as const) {
      expect(isUser({...user,role})).toBe(true);
      expect(toFrontendRole(role)).toBe(role.toLowerCase());
    }
    for(const bad of [null,0,{}, {...user,userId:"1"}, {...user,email:1},{...user,firstName:1},{...user,lastName:1},{...user,role:"OTHER"}]) expect(isUser(bad)).toBe(false);
    for(const key of Object.keys(user)) expect(isUser(Object.fromEntries(Object.entries(user).filter(([k])=>k!==key)))).toBe(false);
  });
});
