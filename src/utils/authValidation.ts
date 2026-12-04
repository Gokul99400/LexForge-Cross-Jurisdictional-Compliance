export interface PasswordRuleResult {
  id: string;
  label: string;
  passed: boolean;
}

export interface PasswordStrengthResult {
  score: number; // 0..4
  label: 'Weak' | 'Fair' | 'Good' | 'Strong';
  isValid: boolean;
  rules: PasswordRuleResult[];
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const SPECIAL_CHAR_RE = /[!@#$%^&*()_+\-=[\]{}|;:'",.<>?/\\~`]/;

export function isValidEmail(email: string): boolean {
  return EMAIL_RE.test(email.trim());
}

export function evaluatePasswordStrength(password: string): PasswordStrengthResult {
  const rules: PasswordRuleResult[] = [
    { id: 'length', label: 'At least 10 characters', passed: password.length >= 10 && password.length <= 128 },
    { id: 'upper', label: 'One uppercase letter', passed: /[A-Z]/.test(password) },
    { id: 'lower', label: 'One lowercase letter', passed: /[a-z]/.test(password) },
    { id: 'digit', label: 'One number', passed: /\d/.test(password) },
    { id: 'special', label: 'One special character', passed: SPECIAL_CHAR_RE.test(password) },
  ];

  const passedCount = rules.filter((r) => r.passed).length;
  const isValid = passedCount === rules.length;

  let score = 0;
  let label: PasswordStrengthResult['label'] = 'Weak';
  if (passedCount >= 5 && password.length >= 12) {
    score = 4;
    label = 'Strong';
  } else if (passedCount === 5) {
    score = 3;
    label = 'Good';
  } else if (passedCount >= 3) {
    score = 2;
    label = 'Fair';
  } else if (password.length > 0) {
    score = 1;
    label = 'Weak';
  }

  return { score, label, isValid, rules };
}
