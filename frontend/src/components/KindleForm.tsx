import { useContext, useState } from 'react';
import { Alert, Button, Form } from 'react-bootstrap';
import { KindleContext } from '../context/KindleContext';
import { useConfig } from '../context/ConfigProvider';
import apiClient from '../utilities/apiClient';

export default function KindleForm({ onBack }: { onBack: () => void }) {
    const { settings, update } = useContext(KindleContext);
    const { UI_BASE_COLOR } = useConfig();
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const [starttls, setStarttls] = useState(settings?.starttls ?? true);

    async function submit(form?: HTMLFormElement) {
        setBusy(true);
        setError('');
        try {
            if (form) {
                const values = Object.fromEntries(new FormData(form));
                const response = await apiClient.put('/api/user/kindle', {
                    ...values, port: Number(values.port), starttls,
                });
                update(response.data.settings);
            } else {
                await apiClient.delete('/api/user/kindle');
                update(null);
            }
            onBack();
        } catch (err) {
            setError((err as Error).message);
        } finally {
            setBusy(false);
        }
    }

    return (
        <Form onSubmit={event => { event.preventDefault(); void submit(event.currentTarget); }}>
            <h5>Send to Kindle</h5>
            {error && <Alert variant="danger">{error}</Alert>}
            <fieldset disabled={busy}>
                <div className="d-flex gap-2">
                    <Form.Group controlId="smtp-host" className="flex-grow-1">
                        <Form.Label>SMTP host</Form.Label>
                        <Form.Control name="host" required defaultValue={settings?.host} placeholder="smtp.example.com" />
                    </Form.Group>
                    <Form.Group controlId="smtp-port" className="w-25">
                        <Form.Label>Port</Form.Label>
                        <Form.Control name="port" type="number" required min={1} max={65535} defaultValue={settings?.port ?? 587} />
                    </Form.Group>
                </div>
                <Form.Check className="my-2" id="smtp-starttls" label="Use STARTTLS" checked={starttls}
                            onChange={event => setStarttls(event.target.checked)} />
                <Form.Text>{starttls ? 'STARTTLS typically uses port 587.' : 'Implicit TLS typically uses port 465.'}</Form.Text>
                <Form.Group controlId="smtp-user" className="mt-2">
                    <Form.Label>Username</Form.Label>
                    <Form.Control name="username" required defaultValue={settings?.username} autoComplete="off" />
                </Form.Group>
                <Form.Group controlId="smtp-password" className="mt-2">
                    <Form.Label>Password</Form.Label>
                    <Form.Control name="password" type="password" autoComplete="new-password" required={!settings}
                                  placeholder={settings ? 'Leave blank to keep saved password' : ''} />
                    {settings && <Form.Text>Re-enter when changing server, port, TLS mode or username.</Form.Text>}
                </Form.Group>
                <Form.Group controlId="smtp-from" className="mt-2">
                    <Form.Label>From address</Form.Label>
                    <Form.Control name="from_address" type="email" required defaultValue={settings?.from_address} />
                    <Form.Text>Approve this sender in your Amazon personal document settings.</Form.Text>
                </Form.Group>
                <Form.Group controlId="kindle-to" className="mt-2">
                    <Form.Label>Send-to-Kindle address</Form.Label>
                    <Form.Control name="kindle_address" type="email" required defaultValue={settings?.kindle_address} placeholder="name@kindle.com" />
                </Form.Group>
                <div className="d-flex gap-2 mt-3">
                    <Button type="submit" variant={UI_BASE_COLOR}>{busy ? 'Working…' : 'Save'}</Button>
                    <Button variant="secondary" onClick={onBack}>Cancel</Button>
                    {settings && <Button className="ms-auto" variant="outline-danger" onClick={() => {
                        if (window.confirm('Remove your saved SMTP and Kindle settings?')) void submit();
                    }}>Remove</Button>}
                </div>
            </fieldset>
        </Form>
    );
}
