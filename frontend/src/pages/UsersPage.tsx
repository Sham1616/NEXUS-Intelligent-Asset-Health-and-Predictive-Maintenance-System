import React, { useEffect, useState } from 'react';
import { Plus, X } from 'lucide-react';
import { ErrorBanner, LoadingState } from '../components/ui/States';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import { userService } from '../services/nexusApi';
import type { User } from '../types';
import { formatDateTime, formatRoleLabel } from '../utils/formatters';

export const UsersPage: React.FC = () => {
  const { showToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [modalOpen, setModalOpen] = useState(false);

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState('technician');
  const [department, setDepartment] = useState('');

  const loadUsers = async () => {
    setError(null);
    try {
      setUsers(await userService.list());
    } catch (err) {
      setError(extractApiError(err, 'Failed to load users.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadUsers();
  }, []);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await userService.create({ full_name: fullName, email, password, role, department });
      showToast('User created.', 'success');
      setModalOpen(false);
      setFullName('');
      setEmail('');
      setPassword('');
      await loadUsers();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to create user.'), 'error');
    }
  };

  const toggleActive = async (u: User) => {
    try {
      await userService.update(u.id, { is_active: !u.is_active });
      showToast(`${u.full_name} ${u.is_active ? 'deactivated' : 'activated'}.`, 'success');
      await loadUsers();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to update user status.'), 'error');
    }
  };

  if (loading) return <LoadingState message="Loading users..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadUsers} />;

  return (
    <div className="space-y-5">
      <div className="flex justify-end">
        <button
          onClick={() => setModalOpen(true)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#2563EB] px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
        >
          <Plus className="h-4 w-4" />
          Add User
        </button>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Email</th>
              <th className="px-4 py-3">Role</th>
              <th className="px-4 py-3">Department</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Created</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {users.map((u) => (
              <tr key={u.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-semibold text-slate-900">{u.full_name}</td>
                <td className="px-4 py-3 text-slate-600">{u.email}</td>
                <td className="px-4 py-3 font-medium text-slate-700">{formatRoleLabel(u.role)}</td>
                <td className="px-4 py-3 text-slate-600">{u.department || '—'}</td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded-md px-2 py-0.5 text-xs font-medium ${
                      u.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'
                    }`}
                  >
                    {u.is_active ? 'Active' : 'Inactive'}
                  </span>
                </td>
                <td className="px-4 py-3 text-slate-500">{formatDateTime(u.created_at)}</td>
                <td className="px-4 py-3 text-right">
                  <button
                    onClick={() => toggleActive(u)}
                    className="rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    {u.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-semibold text-slate-900">Create User</h3>
              <button onClick={() => setModalOpen(false)} className="text-slate-400 hover:text-slate-600">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreateUser} className="mt-4 space-y-3 text-xs">
              <div>
                <label className="font-semibold text-slate-700">Full Name</label>
                <input required value={fullName} onChange={(e) => setFullName(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
              </div>
              <div>
                <label className="font-semibold text-slate-700">Email</label>
                <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
              </div>
              <div>
                <label className="font-semibold text-slate-700">Password</label>
                <input required minLength={8} type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700">Role</label>
                  <select value={role} onChange={(e) => setRole(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2">
                    <option value="technician">Technician</option>
                    <option value="maintenance_manager">Maintenance Manager</option>
                    <option value="admin">Admin</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-slate-700">Department</label>
                  <input value={department} onChange={(e) => setDepartment(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
                </div>
              </div>
              <div className="flex justify-end gap-3 pt-2">
                <button type="button" onClick={() => setModalOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 font-medium text-slate-700">Cancel</button>
                <button type="submit" className="rounded-lg bg-[#2563EB] px-4 py-2 font-semibold text-white">Create</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
