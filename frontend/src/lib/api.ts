/**
 * API Client for KavachAI Backend
 * Handles authentication, policies, claims, and real-time data
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface ApiResponse<T = any> {
  data?: T;
  error?: string;
  message?: string;
}

export interface Worker {
  id: string;
  name: string;
  phone: string;
  email?: string;
  platform: string;
  dark_store: {
    id: string;
    name: string;
    platform: string;
    city: string;
    address: string;
    latitude: number;
    longitude: number;
  };
  average_weekly_earnings: number;
  hourly_rate: number;
  is_verified: boolean;
  total_claims: number;
  total_payout_received: number;
  active_policy?: Policy;
}

export interface DarkStore {
  id: string;
  name: string;
  platform: string;
  city: string;
  state: string;
  address: string;
  pincode: string;
  latitude: number;
  longitude: number;
  delivery_radius_km: number;
  node_risk_score: number;
}

export interface Policy {
  id: string;
  policy_number: string;
  weekly_premium: number;
  coverage_cap: number;
  risk_tier: string;
  risk_score: number;
  start_date: string;
  end_date: string;
  status: string;
  payment_status: string;
  remaining_coverage: number;
  total_claims_this_week: number;
  total_payout_this_week: number;
  covered_triggers: string[];
}

export interface Claim {
  id: string;
  claim_number: string;
  policy_id: string;
  trigger_type: string;
  trigger_time: string;
  disruption_duration_minutes: number;
  estimated_income_loss: number;
  payout_amount?: number;
  status: string;
  fraud_score: number;
  processing_tier: string;
  created_at: string;
}

export interface SignalReading {
  id: string;
  signal_type: string;
  severity: string;
  signal_timestamp: string;
  confidence_score: number;
  [key: string]: any;
}

export interface QuoteRequest {
  dark_store_id: string;
  weekly_earnings: number;
}

export interface QuoteResponse {
  dark_store_id: string;
  dark_store_name: string;
  city: string;
  platform: string;
  risk_score: number;
  risk_tier: string;
  weekly_premium: number;
  coverage_cap: number;
  pricing_factors: Record<string, any>;
  quote_valid_until: string;
  covered_triggers: string[];
}

export interface PurchaseRequest {
  dark_store_id: string;
  weekly_earnings: number;
  worker_id: string;
}

export interface PurchaseResponse {
  policy_id: string;
  policy_number: string;
  status: string;
  message: string;
  weekly_premium: number;
  coverage_cap: number;
  risk_tier: string;
  start_date: string;
  end_date: string;
  razorpay_order_id?: string;
}

class ApiClient {
  private accessToken: string | null = null;

  constructor() {
    // Load token from localStorage on initialization
    if (typeof window !== 'undefined') {
      this.accessToken = localStorage.getItem('kavach_token');
    }
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<ApiResponse<T>> {
    const url = `${API_BASE_URL}${endpoint}`;
    
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...((options.headers as Record<string, string>) || {}),
    };

    // Add authorization header if token exists
    if (this.accessToken) {
      headers['Authorization'] = `Bearer ${this.accessToken}`;
    }

    try {
      const response = await fetch(url, {
        ...options,
        headers: headers as HeadersInit,
      });

      const data = await response.json().catch(() => ({} as T));

      if (!response.ok) {
        throw new Error((data as any).detail || (data as any).message || `HTTP ${response.status}`);
      }

      return { data: data as T };
    } catch (error) {
      console.error('API request failed:', error);
      return { 
        error: error instanceof Error ? error.message : 'Unknown error' 
      };
    }
  }

  // Authentication methods
  async sendOtp(phone: string): Promise<ApiResponse> {
    return this.request('/auth/send-otp', {
      method: 'POST',
      body: JSON.stringify({ phone }),
    });
  }

  async verifyOtp(phone: string, otp: string): Promise<ApiResponse<{ access_token: string; worker_id: string; is_new_user: boolean; worker_data?: Worker }>> {
    const response = await this.request<{ 
      access_token: string; 
      worker_id: string; 
      is_new_user: boolean; 
      worker_data?: Worker 
    }>('/auth/verify-otp', {
      method: 'POST',
      body: JSON.stringify({ phone, otp }),
    });

    if (response.data?.access_token) {
      this.accessToken = response.data.access_token;
      if (typeof window !== 'undefined') {
        localStorage.setItem('kavach_token', response.data.access_token);
      }
    }

    return response;
  }

  async registerWorker(data: {
    phone: string;
    name: string;
    email?: string;
    platform: string;
    platform_worker_id?: string;
    dark_store_id: string;
    average_weekly_earnings: number;
    hourly_rate: number;
    working_hours_per_day: number;
    working_days_per_week: number;
    preferred_language: string;
  }): Promise<ApiResponse<Worker>> {
    return this.request<Worker>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getWorkerProfile(): Promise<ApiResponse<Worker>> {
    return this.request<Worker>('/auth/profile');
  }

  async updateWorkerProfile(data: Partial<Worker>): Promise<ApiResponse> {
    return this.request<any>('/auth/profile', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async getDarkStores(platform?: string, city?: string): Promise<ApiResponse<{ dark_stores: DarkStore[]; count: number }>> {
    const params = new URLSearchParams();
    if (platform) params.append('platform', platform);
    if (city) params.append('city', city);
    
    return this.request<{ dark_stores: DarkStore[]; count: number }>(`/auth/dark-stores?${params}`);
  }

  async logout(): Promise<ApiResponse> {
    const response = await this.request<any>('/auth/logout', {
      method: 'POST',
    });

    // Clear token
    this.accessToken = null;
    if (typeof window !== 'undefined') {
      localStorage.removeItem('kavach_token');
    }

    return response;
  }

  // Policy methods
  async getQuote(request: QuoteRequest): Promise<ApiResponse<QuoteResponse>> {
    return this.request<QuoteResponse>('/policies/quote', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async purchasePolicy(request: PurchaseRequest): Promise<ApiResponse<PurchaseResponse>> {
    return this.request<PurchaseResponse>('/policies/purchase', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async verifyPayment(policyId: string, razorpayPaymentId: string): Promise<ApiResponse> {
    return this.request<any>(`/policies/verify-payment/${policyId}`, {
      method: 'POST',
      body: JSON.stringify({ razorpay_payment_id: razorpayPaymentId }),
    });
  }

  async getMyPolicies(): Promise<ApiResponse<{ policies: Policy[]; total_policies: number; active_policy?: Policy }>> {
    return this.request<{ policies: Policy[]; total_policies: number; active_policy?: Policy }>('/policies/my-policies');
  }

  async getPolicyDetails(policyId: string): Promise<ApiResponse<Policy>> {
    return this.request<Policy>(`/policies/${policyId}`);
  }

  // Claims methods
  async getMyClaims(): Promise<ApiResponse<{ claims: Claim[]; total_claims: number }>> {
    return this.request<{ claims: Claim[]; total_claims: number }>('/claims/my-claims');
  }

  async getClaimDetails(claimId: string): Promise<ApiResponse<Claim>> {
    return this.request<Claim>(`/claims/${claimId}`);
  }

  // Signal methods
  async getRecentSignals(limit: number = 10): Promise<ApiResponse<{ signals: SignalReading[] }>> {
    return this.request<{ signals: SignalReading[] }>(`/signals/recent?limit=${limit}`);
  }

  async getSignalHistory(signalType?: string, hours: number = 24): Promise<ApiResponse<{ signals: SignalReading[] }>> {
    const params = new URLSearchParams();
    if (signalType) params.append('signal_type', signalType);
    params.append('hours', hours.toString());
    
    return this.request<{ signals: SignalReading[] }>(`/signals/history?${params}`);
  }

  // Utility methods
  isAuthenticated(): boolean {
    return !!this.accessToken;
  }

  getAccessToken(): string | null {
    return this.accessToken;
  }

  clearAuth(): void {
    this.accessToken = null;
    if (typeof window !== 'undefined') {
      localStorage.removeItem('kavach_token');
    }
  }

  // Real-time WebSocket connection (for future implementation)
  connectWebSocket(): WebSocket | null {
    if (!this.accessToken) return null;

    const wsUrl = API_BASE_URL.replace('http', 'ws') + '/ws';
    const ws = new WebSocket(`${wsUrl}?token=${this.accessToken}`);

    ws.onopen = () => {
      console.log('WebSocket connected');
    };

    ws.onclose = () => {
      console.log('WebSocket disconnected');
    };

    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };

    return ws;
  }
}

// Create singleton instance
export const apiClient = new ApiClient();

// React hook for API client
export function useApiClient() {
  return apiClient;
}

// End of ApiClient file
