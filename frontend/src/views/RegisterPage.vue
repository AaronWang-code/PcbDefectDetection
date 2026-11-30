<script setup>
import { computed, ref } from 'vue'
import { Hide, View } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { register } from '../api/auth'

const router = useRouter()
const username = ref('')
const email = ref('')
const password = ref('')
const confirmPassword = ref('')
const showPassword = ref(false)
const showConfirmPassword = ref(false)
const isSubmitting = ref(false)
const submitMessage = ref('')
const submitMessageType = ref('')
const errors = ref({
  username: '',
  email: '',
  password: '',
  confirmPassword: '',
})

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const passwordRules = computed(() => ({
  length: password.value.length >= 8,
  upper: /[A-Z]/.test(password.value),
  lower: /[a-z]/.test(password.value),
  digit: /\d/.test(password.value),
}))

function validateUsername() {
  errors.value.username = username.value.trim()
    ? ''
    : '\u8bf7\u8f93\u5165\u7528\u6237\u540d'
}

function validateEmail() {
  const value = email.value.trim()
  errors.value.email = !value
    ? '\u8bf7\u8f93\u5165\u90ae\u7bb1'
    : !emailPattern.test(value)
      ? '\u8bf7\u8f93\u5165\u6709\u6548\u7684\u90ae\u7bb1\u5730\u5740'
      : ''
}

function validatePassword() {
  const rules = passwordRules.value
  errors.value.password =
    rules.length && rules.upper && rules.lower && rules.digit
      ? ''
      : '\u5bc6\u7801\u9700\u5305\u542b 8 \u4e2a\u5b57\u7b26\u3001\u5927\u5199\u5b57\u6bcd\u3001\u5c0f\u5199\u5b57\u6bcd\u548c\u6570\u5b57'
}

function validateConfirmPassword() {
  errors.value.confirmPassword = !confirmPassword.value
    ? '\u8bf7\u518d\u6b21\u8f93\u5165\u5bc6\u7801'
    : confirmPassword.value !== password.value
      ? '\u4e24\u6b21\u8f93\u5165\u7684\u5bc6\u7801\u4e0d\u4e00\u81f4'
      : ''
}

function validateForm() {
  validateUsername()
  validateEmail()
  validatePassword()
  validateConfirmPassword()
  return !Object.values(errors.value).some(Boolean)
}

async function submitForm() {
  submitMessage.value = ''
  submitMessageType.value = ''

  if (!validateForm()) return

  isSubmitting.value = true

  try {
    const response = await register({
      username: username.value.trim(),
      email: email.value.trim(),
      password: password.value,
    })
    const envelope = response.data

    if (envelope?.code !== 200) {
      throw new Error(envelope?.message || '\u6ce8\u518c\u5931\u8d25\uff0c\u8bf7\u68c0\u67e5\u8f93\u5165\u4fe1\u606f')
    }

    if (!envelope.data?.user) {
      submitMessageType.value = 'info'
      submitMessage.value = '\u5f53\u524d\u540e\u7aef\u6ce8\u518c\u63a5\u53e3\u4ecd\u4e3a\u5360\u4f4d\u5b9e\u73b0\uff0c\u672a\u521b\u5efa\u8d26\u53f7\u3002'
      return
    }

    await router.push({ path: '/login', query: { registered: '1' } })
  } catch (error) {
    submitMessageType.value = 'error'
    submitMessage.value =
      error?.response?.data?.message ||
      error?.message ||
      '\u65e0\u6cd5\u8fde\u63a5\u6ce8\u518c\u63a5\u53e3\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5\u3002'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <main class="register-page">
    <section class="register-card" aria-labelledby="register-title">
      <header class="register-header">
        <img src="/assets/pcbguard-icon.svg" alt="" class="register-icon" />
        <p class="brand-name">PCBGuard</p>
        <h1 id="register-title">&#x521B;&#x5EFA;&#x8D26;&#x53F7;</h1>
        <p class="register-intro">&#x52A0;&#x5165; PCBGuard&#xFF0C;&#x5F00;&#x59CB;&#x4F60;&#x7684;&#x7535;&#x8DEF;&#x677F;&#x68C0;&#x6D4B;&#x5DE5;&#x4F5C;&#x3002;</p>
      </header>

      <form class="register-form" novalidate @submit.prevent="submitForm">
        <div class="field-group">
          <label for="username">&#x7528;&#x6237;&#x540D;</label>
          <input
            id="username"
            v-model="username"
            type="text"
            name="username"
            autocomplete="username"
            placeholder="pcb-inspector"
            :aria-invalid="Boolean(errors.username)"
            :aria-describedby="errors.username ? 'username-error' : undefined"
            @blur="validateUsername"
          />
          <p v-if="errors.username" id="username-error" class="field-error" role="alert">
            {{ errors.username }}
          </p>
        </div>

        <div class="field-group">
          <label for="email">&#x90AE;&#x7BB1;</label>
          <input
            id="email"
            v-model="email"
            type="email"
            name="email"
            autocomplete="email"
            placeholder="name@company.com"
            :aria-invalid="Boolean(errors.email)"
            :aria-describedby="errors.email ? 'email-error' : undefined"
            @blur="validateEmail"
          />
          <p v-if="errors.email" id="email-error" class="field-error" role="alert">
            {{ errors.email }}
          </p>
        </div>

        <div class="field-group">
          <label for="password">&#x5BC6;&#x7801;</label>
          <div class="password-input">
            <input
              id="password"
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              name="password"
              autocomplete="new-password"
              placeholder="&#x8BF7;&#x8BBE;&#x7F6E;&#x5BC6;&#x7801;"
              :aria-invalid="Boolean(errors.password)"
              :aria-describedby="errors.password ? 'password-error' : 'password-rules'"
              @blur="validatePassword"
            />
            <button
              type="button"
              class="password-toggle"
              :aria-label="showPassword ? '\u9690\u85cf\u5bc6\u7801' : '\u663e\u793a\u5bc6\u7801'"
              :title="showPassword ? '\u9690\u85cf\u5bc6\u7801' : '\u663e\u793a\u5bc6\u7801'"
              @click="showPassword = !showPassword"
            >
              <component :is="showPassword ? Hide : View" aria-hidden="true" />
            </button>
          </div>
          <div id="password-rules" class="password-rules" aria-label="Password requirements">
            <span :class="{ 'is-valid': passwordRules.length }">&#x81F3;&#x5C11; 8 &#x4E2A;&#x5B57;&#x7B26;</span>
            <span :class="{ 'is-valid': passwordRules.upper }">&#x5305;&#x542B;&#x5927;&#x5199;&#x5B57;&#x6BCD;</span>
            <span :class="{ 'is-valid': passwordRules.lower }">&#x5305;&#x542B;&#x5C0F;&#x5199;&#x5B57;&#x6BCD;</span>
            <span :class="{ 'is-valid': passwordRules.digit }">&#x5305;&#x542B;&#x6570;&#x5B57;</span>
          </div>
          <p v-if="errors.password" id="password-error" class="field-error" role="alert">
            {{ errors.password }}
          </p>
        </div>

        <div class="field-group">
          <label for="confirm-password">&#x786E;&#x8BA4;&#x5BC6;&#x7801;</label>
          <div class="password-input">
            <input
              id="confirm-password"
              v-model="confirmPassword"
              :type="showConfirmPassword ? 'text' : 'password'"
              name="confirm-password"
              autocomplete="new-password"
              placeholder="&#x8BF7;&#x518D;&#x6B21;&#x8F93;&#x5165;&#x5BC6;&#x7801;"
              :aria-invalid="Boolean(errors.confirmPassword)"
              :aria-describedby="errors.confirmPassword ? 'confirm-password-error' : undefined"
              @blur="validateConfirmPassword"
            />
            <button
              type="button"
              class="password-toggle"
              :aria-label="showConfirmPassword ? '\u9690\u85cf\u5bc6\u7801' : '\u663e\u793a\u5bc6\u7801'"
              :title="showConfirmPassword ? '\u9690\u85cf\u5bc6\u7801' : '\u663e\u793a\u5bc6\u7801'"
              @click="showConfirmPassword = !showConfirmPassword"
            >
              <component :is="showConfirmPassword ? Hide : View" aria-hidden="true" />
            </button>
          </div>
          <p v-if="errors.confirmPassword" id="confirm-password-error" class="field-error" role="alert">
            {{ errors.confirmPassword }}
          </p>
        </div>

        <button class="submit-button" type="submit" :disabled="isSubmitting">
          <span v-if="isSubmitting" class="submit-spinner" aria-hidden="true"></span>
          {{ isSubmitting ? '\u6B63\u5728\u521B\u5EFA\u2026' : '\u521B\u5EFA\u8D26\u53F7' }}
        </button>

        <p
          v-if="submitMessage"
          class="submit-message"
          :class="'submit-message--' + submitMessageType"
          role="status"
          aria-live="polite"
        >
          {{ submitMessage }}
        </p>
      </form>

      <p class="login-link">
        &#x5DF2;&#x6709;&#x8D26;&#x53F7;&#xFF1F;
        <router-link to="/login">&#x8FD4;&#x56DE;&#x767B;&#x5F55;</router-link>
      </p>
    </section>
  </main>
</template>

<style scoped>
:global(*) {
  box-sizing: border-box;
}

:global(body) {
  margin: 0;
  min-width: 320px;
  background: #f5f4ed;
  color: #141413;
  font-family: Arial, system-ui, sans-serif;
}

:global(button),
:global(input) {
  font: inherit;
}

.register-page {
  display: grid;
  place-items: center;
  min-height: 100svh;
  padding: 32px 20px;
  background: #f5f4ed;
}

.register-card {
  width: min(100%, 440px);
  padding: clamp(28px, 5vw, 44px);
  border: 1px solid #f0eee6;
  border-radius: 16px;
  background: #faf9f5;
  box-shadow: rgba(0, 0, 0, 0.05) 0 4px 24px;
}

.register-header {
  text-align: center;
}

.register-icon {
  width: 56px;
  height: 56px;
  padding: 6px;
  border-radius: 16px;
  background: #e7fbf7;
}

.brand-name {
  margin: 14px 0 0;
  color: #0d6b65;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.register-header h1 {
  margin: 24px 0 0;
  color: #141413;
  font-family: Georgia, serif;
  font-size: 38px;
  font-weight: 500;
  line-height: 1.15;
}

.register-intro {
  margin: 14px 0 0;
  color: #5e5d59;
  font-size: 14px;
  line-height: 1.6;
}

.register-form {
  display: grid;
  gap: 18px;
  margin-top: 32px;
}

.field-group {
  display: grid;
  gap: 8px;
}

.field-group label {
  color: #4d4c48;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
}

.field-group input {
  width: 100%;
  min-height: 48px;
  padding: 10px 14px;
  border: 1px solid #d8d5cb;
  border-radius: 12px;
  outline: none;
  background: #ffffff;
  color: #141413;
  transition: border-color 160ms ease, box-shadow 160ms ease;
}

.field-group input::placeholder {
  color: #87867f;
}

.field-group input:hover {
  border-color: #b0aea5;
}

.field-group input:focus {
  border-color: #0d6b65;
  box-shadow: 0 0 0 3px rgba(13, 107, 101, 0.14);
}

.field-group input[aria-invalid='true'] {
  border-color: #b53333;
}

.password-input {
  position: relative;
}

.password-input input {
  padding-right: 52px;
}

.password-toggle {
  position: absolute;
  top: 3px;
  right: 4px;
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: #5e5d59;
  cursor: pointer;
}

.password-toggle:hover,
.password-toggle:focus-visible {
  background: #e8e6dc;
  color: #141413;
  outline: none;
}

.password-rules {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 5px 12px;
  color: #87867f;
  font-size: 12px;
  line-height: 1.45;
}

.password-rules span::before {
  display: inline-block;
  width: 6px;
  height: 6px;
  margin: 0 6px 1px 0;
  border-radius: 50%;
  background: #b0aea5;
  content: '';
}

.password-rules .is-valid {
  color: #0d6b65;
}

.password-rules .is-valid::before {
  background: #21a89b;
}

.field-error {
  margin: -1px 0 0;
  color: #b53333;
  font-size: 13px;
  line-height: 1.45;
}

.submit-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 50px;
  margin-top: 4px;
  padding: 12px 18px;
  border: 1px solid #0d6b65;
  border-radius: 11px;
  background: #0d6b65;
  color: #faf9f5;
  cursor: pointer;
  font-size: 15px;
  font-weight: 700;
  transition: background 160ms ease, box-shadow 160ms ease;
}

.submit-button:hover:not(:disabled),
.submit-button:focus-visible {
  background: #095a55;
  box-shadow: 0 0 0 3px rgba(13, 107, 101, 0.16);
  outline: none;
}

.submit-button:disabled {
  cursor: wait;
  opacity: 0.72;
}

.submit-spinner {
  width: 15px;
  height: 15px;
  border: 2px solid rgba(250, 249, 245, 0.42);
  border-top-color: #faf9f5;
  border-radius: 50%;
  animation: spin 700ms linear infinite;
}

.submit-message {
  margin: -2px 0 0;
  font-size: 13px;
  line-height: 1.5;
}

.submit-message--info {
  color: #0d6b65;
}

.submit-message--error {
  color: #b53333;
}

.login-link {
  margin: 26px 0 0;
  color: #5e5d59;
  font-size: 14px;
  line-height: 1.5;
  text-align: center;
}

.login-link a {
  color: #0d6b65;
  font-weight: 700;
  text-decoration: none;
}

.login-link a:hover,
.login-link a:focus-visible {
  text-decoration: underline;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 480px) {
  .register-page {
    align-items: start;
    padding: 20px 14px;
  }

  .register-card {
    padding: 28px 20px;
  }

  .register-header h1 {
    font-size: 34px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .field-group input,
  .submit-button {
    transition: none;
  }

  .submit-spinner {
    animation: none;
  }
}
</style>
