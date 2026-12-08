"""Route decoded commands into the live campaign until that campaign closes."""
from .contract import Bad
from .messages import error_receipt, read_request


class Session:
    def __init__(self, factory):
        self.factory = factory
        self.campaign = None

    def route(self, action, values):
        if action == 'start':
            if self.campaign is not None:
                raise Bad('already_open')
            self.campaign = self.factory(*values)
            return {'label':self.campaign.label,'revision':0}
        if self.campaign is None:
            raise Bad('no_campaign')
        result = getattr(self.campaign,action)(*values)
        if action == 'end':
            self.campaign = None
        return result

    def accept(self, body):
        action = None
        try:
            action, values = read_request(body)
            return {'event':action,**self.route(action,values)}
        except Bad as error:
            return error_receipt(action,error)
