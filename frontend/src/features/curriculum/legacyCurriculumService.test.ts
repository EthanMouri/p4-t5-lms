import { beforeEach, afterEach, expect, it, vi } from 'vitest';
import { curriculumAPIService } from '../../api/CurriculumAPIService';
import { getCourseCatalog } from '../../services/courseService';
import type { Course } from '../../types';
import type { NewCurriculum } from './curriculum';
vi.mock('../../api/CurriculumAPIService', () => ({ curriculumAPIService: { getCurricula: vi.fn(), createCurriculum: vi.fn() } }));
vi.mock('../../services/courseService', () => ({ getCourseCatalog: vi.fn() }));
const draft: NewCurriculum = { title: 'Program', description: 'Description', category: 'Development', level: 'Beginner', courseIds: [2, 999, 1] };
beforeEach(() => { vi.resetModules(); vi.resetAllMocks(); localStorage.clear(); });
afterEach(() => vi.unstubAllEnvs());
it('uses demo persistence and preserves ordered available course references', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'true');
    const service = await import('./curriculumService');
    const original = await service.getCurricula();
    expect(original.length).toBeGreaterThan(0);
    const created = await service.createCurriculum(draft);
    expect(created.id).toBeGreaterThan(Math.max(...original.map(c => c.id)));
    expect(await service.getCurriculum(created.id)).toEqual(created);
    expect(await service.getCurriculum(-1)).toBeUndefined();
    expect((await service.getCurricula()).length).toBe(original.length + 1);
    const second = await service.createCurriculum(draft);
    expect(second.id).toBe(created.id + 1);
    const list = [{ id: 1, title: 'One' }, { id: 2, title: 'Two' }] as Course[];
    vi.mocked(getCourseCatalog).mockResolvedValue(list);
    expect(await service.getCurriculumCourses(created)).toEqual([list[1], list[0]]);
});
it('uses backend when mock disabled without browser persistence', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'false');
    const value = { ...draft, id: 10, theme: ['#000', '#fff'] as [
            string,
            string
        ] };
    vi.mocked(curriculumAPIService.getCurricula).mockResolvedValue([value]);
    vi.mocked(curriculumAPIService.createCurriculum).mockResolvedValue(value);
    const service = await import('./curriculumService');
    expect(await service.getCurricula()).toEqual([value]);
    expect(await service.createCurriculum(draft)).toEqual(value);
    expect(curriculumAPIService.createCurriculum).toHaveBeenCalledWith(draft);
    expect(localStorage.length).toBe(0);
});
