"use client";

import React, { createContext, useContext, useEffect, useState, ReactNode } from 'react';
import { useRouter } from 'next/navigation';
import { apiClient, Worker, ApiResponse } from '@/lib/api';

interface AuthContextType {
  user: Worker | null;
  loading: boolean;
  isAuthenticated: boolean;
  login: (phone: string, otp: string) => Promise<{ success: boolean; error?: string; isNewUser?: boolean }>;
  register: (data: RegisterData) => Promise<{ success: boolean; error?: string }>;
  logout: () => void;
  sendOtp: (phone: string) => Promise<{ success: boolean; error?: string }>;
  refreshProfile: () => Promise<void>;
}

interface RegisterData {
  phone: string;
  name: string;
  email?: string;
  platform: string;
  dark_store_id: string;
  average_weekly_earnings: number;
  hourly_rate: number;
  working_hours_per_day: number;
  working_days_per_week: number;
  preferred_language: string;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Worker | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();

  // Check authentication status on mount
  useEffect(() => {
    const checkAuth = async () => {
      if (apiClient.isAuthenticated()) {
        try {
          const response = await apiClient.getWorkerProfile();
          if (response.data) {
            setUser(response.data);
          } else {
            // Token is invalid, clear it
            apiClient.clearAuth();
          }
        } catch (error) {
          console.error('Failed to fetch user profile:', error);
          apiClient.clearAuth();
        }
      }
      setLoading(false);
    };

    checkAuth();
  }, []);

  const sendOtp = async (phone: string): Promise<{ success: boolean; error?: string }> => {
    try {
      const response = await apiClient.sendOtp(phone);
      if (response.error) {
        return { success: false, error: response.error };
      }
      return { success: true };
    } catch (error) {
      return { 
        success: false, 
        error: error instanceof Error ? error.message : 'Failed to send OTP' 
      };
    }
  };

  const login = async (phone: string, otp: string): Promise<{ success: boolean; error?: string; isNewUser?: boolean }> => {
    try {
      setLoading(true);
      const response = await apiClient.verifyOtp(phone, otp);
      
      if (response.error) {
        return { success: false, error: response.error };
      }

      if (response.data?.worker_data) {
        setUser(response.data.worker_data);
        return { 
          success: true, 
          isNewUser: response.data.is_new_user 
        };
      }

      return { success: true, isNewUser: response.data?.is_new_user || false };
    } catch (error) {
      return { 
        success: false, 
        error: error instanceof Error ? error.message : 'Login failed' 
      };
    } finally {
      setLoading(false);
    }
  };

  const register = async (data: RegisterData): Promise<{ success: boolean; error?: string }> => {
    try {
      setLoading(true);
      const response = await apiClient.registerWorker(data);
      
      if (response.error) {
        return { success: false, error: response.error };
      }

      if (response.data) {
        setUser(response.data);
        return { success: true };
      }

      return { success: false, error: 'Registration failed' };
    } catch (error) {
      return { 
        success: false, 
        error: error instanceof Error ? error.message : 'Registration failed' 
      };
    } finally {
      setLoading(false);
    }
  };

  const logout = async () => {
    try {
      await apiClient.logout();
    } catch (error) {
      console.error('Logout error:', error);
    } finally {
      setUser(null);
      router.push('/');
    }
  };

  const refreshProfile = async () => {
    if (!apiClient.isAuthenticated()) return;

    try {
      const response = await apiClient.getWorkerProfile();
      if (response.data) {
        setUser(response.data);
      }
    } catch (error) {
      console.error('Failed to refresh profile:', error);
    }
  };

  const value: AuthContextType = {
    user,
    loading,
    isAuthenticated: !!user,
    login,
    register,
    logout,
    sendOtp,
    refreshProfile,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

export { AuthContext };
