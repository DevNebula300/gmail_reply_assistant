import { test, expect } from './fixtures';

test.describe('Phase 1-6 End-to-End Tests', () => {
  test('Extension side panel flow', async ({ page, extensionId }) => {
    // 1. Navigate to the extension side panel
    await page.goto(`chrome-extension://${extensionId}/sidepanel.html`);

    // 2. Extension Loads and shows Authentication UI
    await expect(page.locator('text=Checking connection status…').or(page.locator('text=Connect Gmail'))).toBeVisible();

    // In a real E2E environment we could automate the OAuth flow.
    // Given we are running against the mock API locally, clicking "Connect Gmail" should mock the auth flow.
    const connectButton = page.locator('button', { hasText: 'Connect Gmail' });
    if (await connectButton.isVisible()) {
      await connectButton.click();
    }

    // After auth, it should show Account and Disconnect
    await expect(page.locator('text=Account')).toBeVisible();
    await expect(page.locator('button', { hasText: 'Disconnect' })).toBeVisible();

    // 3. Context Preview & Loading
    // In mock mode, it uses "thread_mock_001" and fetches the context automatically.
    await expect(page.locator('text=Context preview')).toBeVisible();
    await expect(page.locator('text=Project timeline follow-up').or(page.locator('text=Thread (ck_001) timeline follow-up'))).toBeVisible();

    // 4. Reply generation (Tone, Length, Generate button)
    const generateButton = page.locator('button', { hasText: 'Generate 3 replies' });
    await expect(generateButton).toBeVisible();
    
    // Select Tone and Length
    const toneSelect = page.locator('select[aria-label="Tone"]');
    await toneSelect.selectOption('friendly');
    const lengthSelect = page.locator('select[aria-label="Length"]');
    await lengthSelect.selectOption('short');

    // Click Generate
    await generateButton.click();
    await expect(page.locator('text=Generating…')).toBeVisible();

    // Wait for generation to complete and suggestions to appear
    await expect(page.locator('text=Suggestions')).toBeVisible();
    await expect(page.locator('text=Option 1')).toBeVisible();
    
    // Check for safety warnings in the suggested replies
    // Our mock backend adds a warning to Option 2.
    const option2Warning = page.locator('text=This reply mentions a date commitment');
    await expect(option2Warning).toBeVisible();

    // 5. Selecting a suggestion
    const useThisButton = page.locator('button', { hasText: 'Use this' }).first();
    await useThisButton.click();

    // 6. Selected Draft and Rewrite
    await expect(page.locator('h2:has-text("Selected draft")')).toBeVisible();
    
    // Safety warning should be visible in the selected draft section as well if it was selected,
    // but the first one doesn't have a warning. Let's select the second one.
    const option2Button = page.locator('li').filter({ hasText: 'Option 2' }).locator('button', { hasText: 'Use this' });
    await option2Button.click();
    
    // Now selected draft should show the safety warning
    const selectedDraftWarning = page.locator('section').filter({ hasText: 'Selected draft' }).locator('text=This reply mentions a date commitment');
    await expect(selectedDraftWarning).toBeVisible();

    // Rewrite action
    const rewriteButton = page.locator('button', { hasText: 'Rewrite' });
    await rewriteButton.click();
    await expect(page.locator('text=Rewriting...')).toBeVisible();
    
    // 7. Save Draft
    const saveButton = page.locator('button', { hasText: 'Save Draft' });
    await expect(saveButton).toBeVisible();
    await saveButton.click();
    await expect(page.locator('text=Saving...')).toBeVisible();
    await expect(saveButton).toBeEnabled(); // returns to normal state after saving
  });
});
