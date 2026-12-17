import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Headphones,
  Lock,
  Mail,
  Settings,
  ShieldCheck,
  Zap,
} from 'lucide-react';
import { Logo } from '../components/common/Logo';
import { Button } from '../components/common/Button';
import { Modal } from '../components/common/Modal';
import { useAuth } from '../contexts/AuthContext';
import { authService } from '../services/authService';
import { ApiError } from '../services/api';

const loginSchema = z.object({
  email: z.string().email('Please enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
  rememberMe: z.boolean().default(false),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export const Login: React.FC = () => {
  const navigate = useNavigate();
  const { login } = useAuth();
  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotEmail, setForgotEmail] = useState('');
  const [forgotMessage, setForgotMessage] = useState<string | null>(null);
  const [forgotLoading, setForgotLoading] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '', rememberMe: false },
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      await login(values.email, values.password, values.rememberMe);
      navigate('/', { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setServerError(err.detail);
      } else {
        setServerError('Unable to sign in right now. Verify backend connectivity and try again.');
      }
    }
  };

  const handleForgotSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!forgotEmail.trim()) return;
    setForgotLoading(true);
    setForgotMessage(null);
    try {
      const res = await authService.forgotPassword(forgotEmail.trim());
      setForgotMessage(res.message);
    } catch (err) {
      setForgotMessage(err instanceof Error ? err.message : 'Unable to process request.');
    } finally {
      setForgotLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-[#082B60] relative overflow-hidden">
      {/* Subtle decorative radial lights */}
      <div className="pointer-events-none absolute -top-24 -left-24 w-96 h-96 rounded-full bg-[#1677F2]/25 blur-3xl" />
      <div className="pointer-events-none absolute bottom-0 left-1/3 w-96 h-96 rounded-full bg-cyan-400/10 blur-3xl" />

      {/* Left Brand Showcase Panel */}
      <div className="relative z-10 flex-1 flex flex-col justify-between px-8 sm:px-14 py-10 lg:py-14 text-white">
        <Logo variant="light" size="lg" />

        <div className="my-10 max-w-xl">
          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight leading-tight">
            Extract. Transform.{' '}
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-[#5AB0FF] to-[#34D399]">
              Migrate.
            </span>
          </h1>
          <p className="mt-4 text-base sm:text-lg text-blue-100/85 leading-relaxed">
            Safely convert your MongoDB collections and BSON documents into phpMyAdmin-ready
            MySQL SQL export packages — strictly read-only, zero data loss.
          </p>

          {/* Visual MongoDB -> Engine -> MySQL Flow */}
          <div className="mt-10 flex flex-wrap items-center gap-4 sm:gap-6">
            <div className="flex-1 min-w-[140px] rounded-2xl bg-white/8 border border-blue-300/20 backdrop-blur-md p-5 text-center shadow-xl">
              <div className="w-11 h-11 rounded-xl bg-emerald-500/20 text-emerald-300 flex items-center justify-center mx-auto mb-2.5 font-extrabold text-lg">
                M
              </div>
              <div className="font-bold text-white text-base">MongoDB</div>
              <div className="text-xs text-blue-200/80 mt-0.5">Read-Only Source</div>
            </div>

            <div className="flex flex-col items-center gap-1.5 text-cyan-300">
              <div className="w-10 h-10 rounded-full bg-cyan-400/15 border border-cyan-300/30 flex items-center justify-center">
                <Settings className="w-5 h-5" />
              </div>
              <div className="flex items-center gap-1 text-blue-300">
                <ArrowRight className="w-5 h-5" />
              </div>
            </div>

            <div className="flex-1 min-w-[140px] rounded-2xl bg-white/8 border border-blue-300/20 backdrop-blur-md p-5 text-center shadow-xl">
              <div className="w-11 h-11 rounded-xl bg-blue-500/25 text-sky-300 flex items-center justify-center mx-auto mb-2.5 font-extrabold text-lg">
                SQL
              </div>
              <div className="font-bold text-white text-base">MySQL ZIP</div>
              <div className="text-xs text-blue-200/80 mt-0.5">Ready for cPanel</div>
            </div>
          </div>
        </div>

        {/* Bottom 4 Trust Badges */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-6 border-t border-white/15">
          {[
            { icon: ShieldCheck, label: '100% Read-Only' },
            { icon: Zap, label: 'Batched & Fast' },
            { icon: CheckCircle2, label: 'Validated Exports' },
            { icon: Headphones, label: 'cPanel Ready' },
          ].map(({ icon: Icon, label }) => (
            <div key={label} className="flex items-center gap-2.5 text-blue-100/90">
              <Icon className="w-4.5 h-4.5 text-cyan-300 shrink-0" />
              <span className="text-xs font-semibold">{label}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Right Login Card */}
      <div className="relative z-10 w-full lg:w-[490px] xl:w-[530px] flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md bg-white rounded-3xl shadow-2xl p-8 sm:p-10 border border-white/60">
          <div className="flex justify-center mb-6">
            <Logo variant="dark" size="md" showTagline={false} />
          </div>

          <div className="text-center mb-7">
            <h2 className="text-2xl font-extrabold text-[#10264D]">Admin Login</h2>
            <p className="text-sm text-slate-500 mt-1">Access your migration dashboard</p>
          </div>

          {serverError && (
            <div
              role="alert"
              className="mb-5 rounded-xl bg-red-50 border border-red-200 px-4 py-3 text-xs font-medium text-red-700"
            >
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <div>
              <label htmlFor="email" className="block text-xs font-semibold text-[#10264D] mb-1.5">
                Email Address
              </label>
              <div className="relative">
                <Mail className="w-4.5 h-4.5 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="email"
                  type="email"
                  autoComplete="email"
                  placeholder="admin@company.com"
                  {...register('email')}
                  className="w-full pl-11 pr-4 py-3 text-sm rounded-xl border border-slate-200 bg-slate-50/50 text-[#10264D] placeholder:text-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25 focus:border-[#1677F2]"
                />
              </div>
              {errors.email && (
                <p className="mt-1 text-xs text-[#EF4444] font-medium">{errors.email.message}</p>
              )}
            </div>

            <div>
              <label htmlFor="password" className="block text-xs font-semibold text-[#10264D] mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="w-4.5 h-4.5 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  {...register('password')}
                  className="w-full pl-11 pr-11 py-3 text-sm rounded-xl border border-slate-200 bg-slate-50/50 text-[#10264D] placeholder:text-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25 focus:border-[#1677F2]"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                >
                  {showPassword ? <EyeOff className="w-4.5 h-4.5" /> : <Eye className="w-4.5 h-4.5" />}
                </button>
              </div>
              {errors.password && (
                <p className="mt-1 text-xs text-[#EF4444] font-medium">{errors.password.message}</p>
              )}
            </div>

            <div className="flex items-center justify-between pt-1">
              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-600 cursor-pointer">
                <input
                  type="checkbox"
                  {...register('rememberMe')}
                  className="rounded border-slate-300 text-[#1677F2] focus:ring-[#1677F2]"
                />
                Remember me
              </label>
              <button
                type="button"
                onClick={() => {
                  setForgotMessage(null);
                  setForgotOpen(true);
                }}
                className="text-xs font-semibold text-[#1677F2] hover:text-[#1263CC]"
              >
                Forgot Password?
              </button>
            </div>

            <Button
              type="submit"
              size="lg"
              isLoading={isSubmitting}
              className="w-full mt-2"
            >
              Sign In
            </Button>
          </form>

          <div className="mt-6 pt-5 border-t border-slate-100">
            <div className="flex items-center gap-3 rounded-xl bg-[#EAF3FF]/75 border border-blue-200/70 px-4 py-3">
              <ShieldCheck className="w-5 h-5 text-[#1677F2] shrink-0" />
              <div className="text-xs text-[#10264D]">
                <span className="font-bold text-[#1677F2]">Secure admin access</span>
                <p className="text-slate-600 mt-0.5">
                  Argon2id hashed credentials, JWT sessions, and ephemeral source URI protection.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <Modal
        open={forgotOpen}
        onClose={() => setForgotOpen(false)}
        title="Reset Administrator Password"
        subtitle="Enter your administrator email address to log a password recovery request."
      >
        <form onSubmit={handleForgotSubmit} className="space-y-4">
          <div>
            <label htmlFor="forgot-email" className="block text-xs font-semibold text-[#10264D] mb-1.5">
              Email Address
            </label>
            <input
              id="forgot-email"
              type="email"
              required
              value={forgotEmail}
              onChange={(e) => setForgotEmail(e.target.value)}
              placeholder="admin@company.com"
              className="w-full px-4 py-2.5 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25 focus:border-[#1677F2]"
            />
          </div>
          {forgotMessage && (
            <div className="rounded-xl bg-[#EAF3FF] border border-blue-200 px-4 py-3 text-xs text-[#10264D]">
              {forgotMessage}
            </div>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setForgotOpen(false)}>
              Close
            </Button>
            <Button type="submit" isLoading={forgotLoading}>
              Request Reset
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
