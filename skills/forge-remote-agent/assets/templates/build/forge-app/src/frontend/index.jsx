// Admin configuration page for the agent (build stage). Jira opens it right after install (useAsConfig: true)
// and whenever the agent is not configured. Every call goes to the agent server through invokeRemote(),
// signed by Forge; the agent tests the model, saves it per site, and reports CONFIGURED to Jira.
import React, { useEffect, useState } from 'react';
import ForgeReconciler, {
  Box, Button, Form, FormFooter, FormSection, Label, SectionMessage, Spinner, Stack, Text, Textfield, useForm,
} from '@forge/react';
import { invokeRemote } from '@forge/bridge';

const call = async (method, body) => {
  const res = await invokeRemote({ path: '/atlassian/config', method, body });
  return res.body || {};
};

// UI Kit's useForm implements only part of react-hook-form (no reset), so the form is mounted after the
// configuration has loaded and gets its values as defaultValues.
const ConfigForm = ({ initial, busy, onSave }) => {
  const { handleSubmit, register, getFieldId } = useForm({
    defaultValues: { baseUrl: initial.baseUrl || '', model: initial.model || '', apiKey: '' },
  });
  return (
    <Form onSubmit={handleSubmit(onSave)}>
      <FormSection>
        <Label labelFor={getFieldId('baseUrl')}>Model API base URL (OpenAI-compatible)</Label>
        <Textfield {...register('baseUrl', { required: true })} placeholder="https://api.openai.com/v1" />
        <Label labelFor={getFieldId('model')}>Model</Label>
        <Textfield {...register('model', { required: true })} placeholder="gpt-4o-mini" />
        <Label labelFor={getFieldId('apiKey')}>API key</Label>
        <Textfield {...register('apiKey')} type="password"
          placeholder={initial.configured ? 'Leave empty to keep the saved key' : 'Paste the API key'} />
      </FormSection>
      <FormFooter align="start">
        <Button appearance="primary" type="submit" isDisabled={busy}>{busy ? 'Testing…' : 'Save and activate'}</Button>
      </FormFooter>
    </Form>
  );
};

const App = () => {
  const [state, setState] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    try {
      setState(await call('GET'));
    } catch (e) {
      setNotice({ appearance: 'error', text: `Could not reach the agent server: ${e.message}` });
      setState({});
    }
  };
  useEffect(() => { load(); }, []);

  const save = async (values) => {
    setBusy(true);
    setNotice(null);
    try {
      const r = await call('POST', values);
      setNotice({ appearance: r.ok ? 'success' : 'error', text: r.message });
      if (r.ok) setState(r);
    } catch (e) {
      setNotice({ appearance: 'error', text: e.message });
    }
    setBusy(false);
  };

  const disconnect = async () => {
    setBusy(true);
    try {
      const r = await call('DELETE');
      setNotice({ appearance: 'warning', text: 'Disconnected. Jira pauses the agent until it is configured again.' });
      setState(r);
    } catch (e) {
      setNotice({ appearance: 'error', text: e.message });
    }
    setBusy(false);
  };

  if (state === null) return <Spinner label="Loading configuration" />;

  return (
    <Stack space="space.200">
      <SectionMessage appearance={state.configured ? 'success' : 'information'}>
        <Text>{state.configured
          ? `Configured: model ${state.model}, key ${state.keyHint}. The agent is active on this site.`
          : state.disconnected
            ? 'Disconnected: the agent is paused on this site. Connect a model again to reactivate it.'
            : 'Not configured yet. Connect a model to activate the agent on this site.'}</Text>
      </SectionMessage>
      {notice && <SectionMessage appearance={notice.appearance}><Text>{notice.text}</Text></SectionMessage>}
      <ConfigForm initial={state} busy={busy} onSave={save} />
      {state.configured && (
        <Box><Button appearance="subtle" onClick={disconnect} isDisabled={busy}>Disconnect (pause the agent)</Button></Box>
      )}
      <Text>The key is sent to the agent server and stored there for this site only.</Text>
    </Stack>
  );
};

ForgeReconciler.render(<React.StrictMode><App /></React.StrictMode>);
