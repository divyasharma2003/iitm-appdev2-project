const { createApp } = Vue;

createApp({
  data() {
    return {
      // Auth State
      token: localStorage.getItem('token') || '',
      role: localStorage.getItem('role') || '',
      email: localStorage.getItem('email') || '',
      userId: localStorage.getItem('userId') || '',
      isRegister: false,
      authForm: {
        email: '',
        password: '',
        role: 'Trekker',
        has_asthma: false,
        cardiovascular_condition: false,
        fitness_level: 'Moderate'
      },

      // Navigation & Active View
      activeTab: 'dashboard',

      // Profile & Recommendations Data
      profile: {
        email: '',
        role: '',
        has_asthma: false,
        cardiovascular_condition: false,
        fitness_level: 'Moderate'
      },
      recommendedTreks: [],
      userBookings: [],
      emergencyAlerts: [],

      // Health Telemetry & Chart State
      newMetric: {
        day: '',
        heart_rate: null,
        spo2: null,
        altitude: null
      },
      healthMetrics: [],
      chartInstance: null
    };
  },

  mounted() {
    if (this.token) {
      this.loadDashboardData();
    }
  },

  methods: {
    // --- Authorization Headers ---
    getHeaders() {
      return { Authorization: `Bearer ${this.token}` };
    },

    // --- Authentication Operations ---
    handleAuth() {
      const endpoint = this.isRegister ? '/api/register' : '/api/login';
      axios.post(endpoint, this.authForm)
        .then(res => {
          if (this.isRegister) {
            alert('Registration successful! Please sign in.');
            this.isRegister = false;
          } else {
            this.token = res.data.access_token;
            this.role = res.data.role;
            this.email = res.data.email;
            this.userId = res.data.user_id;

            localStorage.setItem('token', this.token);
            localStorage.setItem('role', this.role);
            localStorage.setItem('email', this.email);
            localStorage.setItem('userId', this.userId);

            this.loadDashboardData();
          }
        })
        .catch(err => {
          const msg = err.response?.data?.message || 'Authentication failed. Please verify your credentials.';
          alert(msg);
        });
    },

    logout() {
      this.token = '';
      this.role = '';
      this.email = '';
      this.userId = '';
      localStorage.clear();
      if (this.chartInstance) {
        this.chartInstance.destroy();
        this.chartInstance = null;
      }
    },

    loadDashboardData() {
      this.fetchProfile();
      this.fetchRecommendedTreks();
      this.fetchUserBookings();
      
      this.$nextTick(() => {
        this.fetchHealthMetricsAndRenderChart();
      });

      if (this.role === 'Doctor' || this.role === 'Admin') {
        this.fetchEmergencyAlerts();
      }
    },

    // --- Medical Profile Management ---
    fetchProfile() {
      axios.get('/api/profile', { headers: this.getHeaders() })
        .then(res => {
          this.profile = {
            email: res.data.email,
            role: res.data.role,
            has_asthma: res.data.has_asthma || false,
            cardiovascular_condition: res.data.cardiovascular_condition || false,
            fitness_level: res.data.fitness_level || 'Moderate'
          };
        })
        .catch(err => {
          if (err.response?.status === 401) {
            this.logout();
          }
        });
    },

    updateProfile() {
      axios.put('/api/profile', this.profile, { headers: this.getHeaders() })
        .then(res => {
          alert(res.data.message || 'Profile updated successfully!');
          this.fetchProfile();
          this.fetchRecommendedTreks();
        })
        .catch(err => {
          const errorMessage = err.response?.data?.message || err.message || "Failed to update profile";
          alert(`Error updating profile: ${errorMessage}`);
        });
    },

    // --- Trek Recommendations & AI Clearance ---
    fetchRecommendedTreks() {
      axios.get('/api/recommended_treks', { headers: this.getHeaders() })
        .then(res => {
          this.recommendedTreks = res.data;
        })
        .catch(err => console.error("Error loading trek recommendations:", err));
    },

    bookTrek(trek) {
      if (!confirm(`Confirm booking for ${trek.name}?`)) return;

      axios.post('/api/book_trek', {
        trek_id: trek.id,
        medical_status: trek.medical_status,
        recommendation_reason: trek.recommendation_reason
      }, { headers: this.getHeaders() })
        .then(res => {
          alert(res.data.message);
          this.fetchRecommendedTreks();
          this.fetchUserBookings();
        })
        .catch(err => {
          alert(err.response?.data?.message || "Booking request failed");
        });
    },

    // --- Bookings & Medical File Uploads ---
    fetchUserBookings() {
      axios.get('/api/bookings', { headers: this.getHeaders() })
        .then(res => {
          this.userBookings = res.data;
        })
        .catch(err => console.error("Error fetching bookings:", err));
    },

    cancelBooking(bookingId) {
      if (!confirm('Are you sure you want to cancel this booking?')) return;

      axios.post(`/api/cancel_booking/${bookingId}`, {}, { headers: this.getHeaders() })
        .then(res => {
          alert(res.data.message);
          this.fetchUserBookings();
          this.fetchRecommendedTreks();
        })
        .catch(err => alert(err.response?.data?.message || "Failed to cancel booking"));
    },

    uploadCertificate(bookingId, event) {
      const file = event.target.files[0];
      if (!file) return;

      const formData = new FormData();
      formData.append('certificate', file);

      axios.post(`/api/upload_certificate/${bookingId}`, formData, {
        headers: {
          ...this.getHeaders(),
          'Content-Type': 'multipart/form-data'
        }
      })
        .then(res => {
          alert(res.data.message);
          this.fetchUserBookings();
        })
        .catch(err => alert(err.response?.data?.message || "Failed to upload certificate"));
    },

    approveClearance(bookingId) {
      axios.post('/api/approve_clearance', { booking_id: bookingId }, { headers: this.getHeaders() })
        .then(res => {
          alert(res.data.message);
          this.fetchUserBookings();
        })
        .catch(err => alert(err.response?.data?.message || "Approval action failed"));
    },

    // --- Telemetry Logging & Chart.js ---
    logHealthMetric() {
      // Format numeric values safely before posting
      const payload = {
        day: this.newMetric.day || 'Check-in',
        heart_rate: this.newMetric.heart_rate !== null ? Number(this.newMetric.heart_rate) : null,
        spo2: this.newMetric.spo2 !== null ? Number(this.newMetric.spo2) : null,
        altitude: this.newMetric.altitude !== null ? Number(this.newMetric.altitude) : null
      };

      axios.post('/api/health_metrics', payload, { headers: this.getHeaders() })
        .then(res => {
          if (res.data.is_emergency) {
            alert(res.data.emergency_warning);
          } else {
            alert(res.data.message || "Health metric recorded successfully!");
          }

          // Reset telemetry form fields
          this.newMetric = { day: '', heart_rate: null, spo2: null, altitude: null };
          
          this.fetchHealthMetricsAndRenderChart();
          this.fetchRecommendedTreks();
          
          if (this.role === 'Doctor' || this.role === 'Admin') {
            this.fetchEmergencyAlerts();
          }
        })
        .catch(err => {
          const msg = err.response?.data?.message || err.message || "Failed to record telemetry";
          alert(`Error: ${msg}`);
        });
    },

    fetchHealthMetricsAndRenderChart() {
      axios.get('/api/health_metrics', { headers: this.getHeaders() })
        .then(res => {
          this.healthMetrics = res.data;
          this.renderChart();
        })
        .catch(err => console.error("Error loading telemetry logs:", err));
    },

    renderChart() {
      const canvas = document.getElementById('healthChart');
      if (!canvas) return;

      const labels = this.healthMetrics.map(m => m.day);
      const spo2Data = this.healthMetrics.map(m => m.spo2);
      const hrData = this.healthMetrics.map(m => m.heart_rate);
      const altData = this.healthMetrics.map(m => m.altitude || 0);

      if (this.chartInstance) {
        this.chartInstance.destroy();
      }

      const ctx = canvas.getContext('2d');
      this.chartInstance = new Chart(ctx, {
        type: 'line',
        data: {
          labels: labels.length ? labels : ['Day 1'],
          datasets: [
            {
              label: 'SpO2 Oxygen (%)',
              data: spo2Data.length ? spo2Data : [98],
              borderColor: '#198754',
              backgroundColor: 'rgba(25, 135, 84, 0.1)',
              yAxisID: 'ySpO2',
              tension: 0.3,
              fill: true
            },
            {
              label: 'Heart Rate (BPM)',
              data: hrData.length ? hrData : [75],
              borderColor: '#dc3545',
              backgroundColor: 'rgba(220, 53, 69, 0.1)',
              yAxisID: 'yHR',
              tension: 0.3
            },
            {
              label: 'Altitude (m)',
              data: altData.length ? altData : [2000],
              borderColor: '#0d6efd',
              borderDash: [5, 5],
              yAxisID: 'yAlt',
              tension: 0.3
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          scales: {
            ySpO2: {
              type: 'linear',
              display: true,
              position: 'left',
              title: { display: true, text: 'SpO2 %' },
              min: 50,
              max: 100
            },
            yHR: {
              type: 'linear',
              display: true,
              position: 'right',
              title: { display: true, text: 'Heart Rate (BPM)' },
              grid: { drawOnChartArea: false },
              min: 40,
              max: 180
            },
            yAlt: {
              type: 'linear',
              display: false,
              min: 0
            }
          }
        }
      });
    },

    // --- Doctor Emergency Monitoring ---
    fetchEmergencyAlerts() {
      axios.get('/api/emergency_alerts', { headers: this.getHeaders() })
        .then(res => {
          this.emergencyAlerts = res.data;
        })
        .catch(err => console.error("Error fetching AMS emergency alerts:", err));
    },

    // --- UI Badge Style Helpers ---
    getBadgeClass(status) {
      switch (status) {
        case 'Recommended':
        case 'Confirmed':
          return 'bg-success';
        case 'Requires Clearance':
          return 'bg-warning text-dark';
        case 'Incompatible':
        case 'Cancelled':
          return 'bg-danger';
        default:
          return 'bg-secondary';
      }
    }
  }
}).mount('#app');