import * as api from "./generated";
import { authorized, authorizedRead } from "./session";

export type { AccountUnit, AdminUser, Preferences, UserSearch, GrantedRole, UpdateUserData } from "./generated";
export class Conflict extends Error {}

type Result<T> = { data: T } | { error: unknown; response?: Response };

function request<T>(sid: string, send: (options: { auth: string; signal: AbortSignal }) => Promise<Result<T>>, access = authorized) {
  return access(sid, async auth => {
    const result = await send({ auth, signal: AbortSignal.timeout(15000) });
    if ("error" in result) {
      if (result.response?.status === 409 && result.error instanceof Error) throw new Conflict(result.error.message);
      throw result.error;
    }
    return result.data;
  });
}

export function units(sid: string) {
  return request<api.AccountUnit[]>(sid, api.listAccountUnits, authorizedRead);
}

export function profile(sid: string) {
  return request<api.UserProfile>(sid, api.getProfile, authorizedRead);
}

export function saveProfile(sid: string, body: api.Preferences) {
  return request<api.UserProfile>(sid, options => api.updatePreferences({ ...options, body }));
}

export function searchUsers(sid: string, body: api.UserSearch) {
  return request<api.UserPage>(sid, options => api.searchUsers({ ...options, body }), authorizedRead);
}

export function createUser(sid: string, body: api.CreateUserWritable) {
  return request<api.AdminUser>(sid, options => api.createUser({ ...options, body }));
}

export function updateUser(sid: string, id: string, body: api.UpdateUserData["body"]) {
  return request<api.AdminUser>(sid, options => api.updateUser({ ...options, path: { id }, body }));
}

export function memories(sid: string) {
  return authorizedRead(sid, async auth => {
    const {data, response} = await api.listMemories({auth, signal:AbortSignal.timeout(15000), throwOnError:true});
    return {items:data, automatic:response.headers.get("X-Automatic-Memory")};
  });
}

export function eraseMemory(sid: string, id?: string) {
  return request<void>(sid, options => id === undefined
    ? api.deleteMemories(options)
    : api.deleteMemory({ ...options, path: { id } }));
}
