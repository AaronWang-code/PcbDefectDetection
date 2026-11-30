<script setup>
import { computed, ref } from 'vue'
import { Hide, View } from '@element-plus/icons-vue'
import { useRoute, useRouter } from 'vue-router'
import { login } from '../api/auth'
import { useUserStore } from '../stores/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const identifier = ref('')
const password = ref('')
const showPassword = ref(false)
const isSubmitting = ref(false)
const submitMessage = ref('')
const submitMessageType = ref('')
const errors = ref({ identifier: '', password: '' })
const registrationNotice = computed(() => route.query.registered === '1')

const identifierPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function validateIdentifier() {
  const value = identifier.value.trim()

  if (!value) {
    errors.value.identifier = '\u8bf7\u8f93\u5165\u90ae\u7bb1\u6216\u7528\u6237\u540d'
  } else if (value.includes('@') && !identifierPattern.test(value)) {
    errors.value.identifier = '\u8bf7\u8f93\u5165\u6709\u6548\u7684\u90ae\u7bb1\u5730\u5740'
  } else {
    errors.value.identifier = ''
  }
}

function validatePassword() {
  errors.value.password = password.value ? '' : '\u8bf7\u8f93\u5165\u5bc6\u7801'
}

function validateForm() {
  validateIdentifier()
  validatePassword()
  return !errors.value.identifier && !errors.value.password
}

async function submitForm() {
  submitMessage.value = ''
  submitMessageType.value = ''

  if (!validateForm()) return

  isSubmitting.value = true

  try {
    const response = await login({
      identifier: identifier.value.trim(),
      password: password.value,
    })

    if (!response?.user) {
      submitMessageType.value = 'info'
      submitMessage.value = '\u767b\u5f55接口未返回用户会话。'
      return
    }

    userStore.setProfile(response.user)
    const redirect = typeof route.query.redirect === 'string' && /^\/(?!\/)/.test(route.query.redirect)
      ? route.query.redirect
      : '/dashboard'
    await router.push(redirect)
  } catch (error) {
    submitMessageType.value = 'error'
    submitMessage.value =
      error?.response?.data?.message ||
      error?.message ||
      '\u65e0\u6cd5\u8fde\u63a5\u767b\u5f55\u63a5\u53e3\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5\u3002'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div class="login-shell">
    <aside class="brand-panel" aria-label="PCBGuard">
      <div class="brand-panel__texture" aria-hidden="true"></div>

      <div class="brand-panel__content">
        <div class="brand-lockup">
          <img src="/assets/pcbguard-icon.svg" alt="" class="brand-lockup__icon" />
          <span>PCBGuard</span>
        </div>

        <div class="brand-copy">
          <h1>&#x8BA9;&#x6BCF;&#x4E00;&#x5757;&#x7535;&#x8DEF;&#x677F;&#xFF0C;&#x90FD;&#x7ECF;&#x5F97;&#x8D77;&#x68C0;&#x67E5;&#x3002;</h1>
          <p>
            &#x4ECE;&#x7F3A;&#x9677;&#x8BC6;&#x522B;&#x5230;&#x8D28;&#x91CF;&#x8FFD;&#x8E2A;&#xFF0C;PCBGuard &#x628A;&#x590D;&#x6742;&#x7684;&#x68C0;&#x6D4B;&#x6D41;&#x7A0B;&#x6574;&#x7406;&#x6210;&#x6E05;&#x6670;&#x3001;&#x53EF;&#x9760;&#x7684;&#x5DE5;&#x4F5C;&#x53F0;&#x3002;
          </p>
        </div>

        <div class="brand-status">
          <span class="brand-status__dot" aria-hidden="true"></span>
          <span>Inspection workspace</span>
        </div>
      </div>
    </aside>

    <main class="auth-panel">
      <section class="auth-content" aria-labelledby="login-title">
        <div class="auth-heading">
          <p class="eyebrow">&#x5B89;&#x5168;&#x5DE5;&#x4F5C;&#x7A7A;&#x95F4;</p>
          <h2 id="login-title">&#x6B22;&#x8FCE;&#x767B;&#x5F55;</h2>
          <p>&#x767B;&#x5F55; PCBGuard&#xFF0C;&#x7EE7;&#x7EED;&#x4F60;&#x7684;&#x68C0;&#x6D4B;&#x5DE5;&#x4F5C;&#x3002;</p>
        </div>

        <p v-if="registrationNotice" class="registration-notice" role="status">
          &#x6CE8;&#x518C;&#x6210;&#x529F;&#xFF0C;&#x8BF7;&#x4F7F;&#x7528;&#x65B0;&#x8D26;&#x53F7;&#x767B;&#x5F55;&#x3002;
        </p>

        <form class="login-form" novalidate @submit.prevent="submitForm">
          <div class="field-group">
            <label for="identifier">&#x90AE;&#x7BB1;&#x6216;&#x7528;&#x6237;&#x540D;</label>
            <input
              id="identifier"
              v-model="identifier"
              type="text"
              name="identifier"
              autocomplete="username"
              placeholder="name@company.com"
              :aria-invalid="Boolean(errors.identifier)"
              :aria-describedby="errors.identifier ? 'identifier-error' : undefined"
              @blur="validateIdentifier"
            />
            <p v-if="errors.identifier" id="identifier-error" class="field-error" role="alert">
              {{ errors.identifier }}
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
                autocomplete="current-password"
                placeholder="&#x8BF7;&#x8F93;&#x5165;&#x5BC6;&#x7801;"
                :aria-invalid="Boolean(errors.password)"
                :aria-describedby="errors.password ? 'password-error' : undefined"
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
            <p v-if="errors.password" id="password-error" class="field-error" role="alert">
              {{ errors.password }}
            </p>
          </div>

          <button class="submit-button" type="submit" :disabled="isSubmitting">
            <span v-if="isSubmitting" class="submit-spinner" aria-hidden="true"></span>
            {{ isSubmitting ? '\u6B63\u5728\u767B\u5F55\u2026' : '\u767B\u5F55' }}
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

        <p class="register-link">
          &#x8FD8;&#x6CA1;&#x6709;&#x8D26;&#x53F7;&#xFF1F;
          <router-link to="/register">&#x6CE8;&#x518C;</router-link>
        </p>

        <p class="legal-copy">
          &#x767B;&#x5F55;&#x5373;&#x8868;&#x793A;&#x4F60;&#x540C;&#x610F; PCBGuard &#x7684;&#x670D;&#x52A1;&#x6761;&#x6B3E;&#x4E0E;&#x9690;&#x79C1;&#x653F;&#x7B56;&#x3002;
        </p>
      </section>
    </main>
  </div>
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

.login-shell {
  display: grid;
  grid-template-columns: minmax(340px, 0.94fr) minmax(480px, 1.06fr);
  min-height: 100svh;
  background: #f5f4ed;
}

.brand-panel {
  position: relative;
  min-height: calc(100svh - 40px);
  margin: 20px;
  overflow: hidden;
  isolation: isolate;
  border-radius: 24px;
  background: #0d6b65;
  color: #faf9f5;
}

.brand-panel__texture {
  position: absolute;
  inset: 0;
  z-index: -1;
  background-image: url('/assets/circuit-board-seamless-pattern.jpg');
  background-position: center;
  background-size: cover;
  opacity: 0.2;
}

.brand-panel__content {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: calc(100svh - 40px);
  padding: clamp(28px, 4vw, 56px);
}

.brand-lockup {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  width: fit-content;
  font-size: 21px;
  font-weight: 600;
}

.brand-lockup__icon {
  width: 48px;
  height: 48px;
  padding: 5px;
  border-radius: 13px;
  background: #f5f4ed;
}

.brand-copy {
  max-width: 520px;
  margin: auto 0;
  padding: 64px 0;
}

.eyebrow {
  margin: 0 0 18px;
  color: #21a89b;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
  line-height: 1.5;
}

.brand-copy h1,
.auth-heading h2 {
  margin: 0;
  font-family: Georgia, serif;
  font-weight: 500;
  letter-spacing: 0;
}

.brand-copy h1 {
  max-width: 480px;
  color: #faf9f5;
  font-size: clamp(36px, 4vw, 62px);
  line-height: 1.12;
}

.brand-copy > p:last-child {
  max-width: 430px;
  margin: 24px 0 0;
  color: rgba(250, 249, 245, 0.78);
  font-size: 16px;
  line-height: 1.6;
}

.brand-status {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: rgba(250, 249, 245, 0.72);
  font-size: 13px;
  letter-spacing: 0.03em;
}

.brand-status__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #f7c948;
  box-shadow: 0 0 0 4px rgba(247, 201, 72, 0.16);
}

.auth-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 0;
  padding: 56px clamp(28px, 7vw, 112px);
}

.auth-content {
  width: min(100%, 420px);
}

.auth-heading h2 {
  color: #141413;
  font-size: clamp(38px, 4vw, 52px);
  line-height: 1.14;
}

.auth-heading > p:last-child {
  margin: 18px 0 0;
  color: #5e5d59;
  font-size: 16px;
  line-height: 1.6;
}

.registration-notice {
  margin: 24px 0 -18px;
  padding: 11px 13px;
  border: 1px solid rgba(33, 168, 155, 0.28);
  border-radius: 10px;
  background: rgba(33, 168, 155, 0.08);
  color: #0d6b65;
  font-size: 13px;
  line-height: 1.5;
}

.login-form {
  display: grid;
  gap: 22px;
  margin-top: 42px;
}

.field-group {
  display: grid;
  gap: 9px;
}

.field-group label {
  color: #4d4c48;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
}

.field-group input {
  width: 100%;
  min-height: 50px;
  padding: 11px 14px;
  border: 1px solid #d8d5cb;
  border-radius: 12px;
  outline: none;
  background: #faf9f5;
  color: #141413;
  transition: border-color 160ms ease, box-shadow 160ms ease, background 160ms ease;
}

.field-group input::placeholder {
  color: #87867f;
}

.field-group input:hover {
  border-color: #b0aea5;
}

.field-group input:focus {
  border-color: #0d6b65;
  background: #ffffff;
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
  top: 4px;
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
  transition: background 160ms ease, box-shadow 160ms ease, transform 160ms ease;
}

.submit-button:hover:not(:disabled) {
  background: #095a55;
  box-shadow: 0 0 0 3px rgba(13, 107, 101, 0.14);
}

.submit-button:focus-visible {
  outline: none;
  box-shadow: 0 0 0 3px rgba(13, 107, 101, 0.2);
}

.submit-button:active:not(:disabled) {
  transform: translateY(1px);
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
  margin: -5px 0 0;
  font-size: 13px;
  line-height: 1.5;
}

.submit-message--info,
.submit-message--success {
  color: #0d6b65;
}

.submit-message--error {
  color: #b53333;
}

.register-link {
  margin: 24px 0 0;
  color: #5e5d59;
  font-size: 14px;
  line-height: 1.5;
  text-align: center;
}

.register-link a {
  color: #0d6b65;
  font-weight: 700;
  text-decoration: none;
}

.register-link a:hover,
.register-link a:focus-visible {
  text-decoration: underline;
}

.legal-copy {
  margin: 28px 0 0;
  color: #87867f;
  font-size: 12px;
  line-height: 1.6;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 900px) {
  .login-shell {
    grid-template-columns: minmax(280px, 0.85fr) minmax(400px, 1.15fr);
  }

  .brand-copy h1 {
    font-size: clamp(34px, 5vw, 48px);
  }

  .auth-panel {
    padding-inline: 40px;
  }
}

@media (max-width: 720px) {
  .login-shell {
    display: block;
  }

  .brand-panel {
    min-height: 252px;
    margin: 12px 12px 0;
    border-radius: 20px;
  }

  .brand-panel__content {
    min-height: 252px;
    padding: 22px;
  }

  .brand-lockup {
    font-size: 18px;
  }

  .brand-lockup__icon {
    width: 42px;
    height: 42px;
  }

  .brand-copy {
    padding: 30px 0 16px;
  }

  .brand-copy .eyebrow,
  .brand-copy > p:last-child,
  .brand-status {
    display: none;
  }

  .brand-copy h1 {
    max-width: 430px;
    font-size: 30px;
  }

  .auth-panel {
    align-items: flex-start;
    padding: 42px 22px 32px;
  }

  .auth-heading h2 {
    font-size: 40px;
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
